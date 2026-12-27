"""
Expenses Tracker Router.
Handles natural text expense logging, 70k limit alert, undo, filtering, reports, and CSV export.
"""
from __future__ import annotations

import csv
import io
import logging
import re
from datetime import datetime, timedelta
from typing import Any
from aiogram import Router, F
from aiogram.filters import Command, StateFilter
from aiogram.types import CallbackQuery, Message, BufferedInputFile

from config import (
    settings,
    get_now,
    get_today_str,
    format_currency,
    format_dt,
)
from database import Database
from keyboards import (
    get_expense_undo_keyboard,
    get_expenses_menu_keyboard,
    get_income_undo_keyboard,
    get_incomes_menu_keyboard,
    get_main_reply_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="expenses_router")


# =============================================================================
# Helper & Parser Functions
# =============================================================================

def _parse_amount_and_label(text: str, require_plus: bool = False) -> tuple[int, str] | None:
    """
    Shared parser for amounts with optional 'k'/'к' shorthand and trailing label.
    When require_plus=True, input must start with '+'.
    """
    cleaned = text.strip()
    if not cleaned or cleaned.startswith("/"):
        return None

    prefix = r"\+\s*" if require_plus else ""
    pattern = rf"^{prefix}(\d+(?:[\s_]\d+)*(?:\.\d+)?)\s*([kKкК]?)\s*(.*)$"
    match = re.match(pattern, cleaned)
    if not match:
        return None

    num_str, k_suffix, label_part = match.groups()
    num_clean = num_str.replace(" ", "").replace("_", "")

    try:
        val = float(num_clean)
        if k_suffix.lower() in ("k", "к"):
            val *= 1000
        amount = int(round(val))
        if amount <= 0:
            return None

        label = label_part.strip() or "General"
        return amount, label
    except (ValueError, OverflowError):
        return None


def parse_expense_text(text: str) -> tuple[int, str] | None:
    """
    Parses natural text starting with numbers.
    Supports 'k' / 'к' shorthand for thousands:
      - '45000 Fast food' -> (45000, 'Fast food')
      - '12k taxi' -> (12000, 'taxi')
      - '25000 coffee' -> (25000, 'coffee')
      - '12.5k lunch' -> (12500, 'lunch')
      - '50 000 groceries' -> (50000, 'groceries')
      - '70k' -> (70000, 'General')
    Returns (amount, category) or None if not matching.
    """
    return _parse_amount_and_label(text, require_plus=False)


def parse_income_text(text: str) -> tuple[int, str] | None:
    """
    Parses natural income text starting with '+':
      - '+500000 salary' -> (500000, 'salary')
      - '+ 150k freelance' -> (150000, 'freelance')
      - '+12.5k bonus' -> (12500, 'bonus')
      - '+500k' -> (500000, 'General')
    Returns (amount, source) or None if not matching.
    """
    return _parse_amount_and_label(text, require_plus=True)


def is_expense_message(text: str | None) -> bool:
    """Filter helper: returns True only if text starts with an expense amount."""
    if not text:
        return False
    return parse_expense_text(text) is not None


def is_income_message(text: str | None) -> bool:
    """Filter helper: returns True only if text starts with '+' and an income amount."""
    if not text:
        return False
    return parse_income_text(text) is not None


def _format_ledger_report_message(
    title: str,
    stats: dict[str, Any],
    date_subtitle: str = "",
    group_key: str = "categories",
    label_key: str = "category",
    group_heading: str = "Grouped Breakdown by Category",
    empty_text: str = "No expenses recorded for this period.",
) -> str:
    """Shared formatter for expense and income period reports."""
    total = stats.get("total", 0)
    count = stats.get("count", 0)
    groups = stats.get(group_key, [])
    recent = stats.get("recent_transactions", [])

    lines = [f"📊 <b>{title}</b>"]
    if date_subtitle:
        lines.append(f"📅 <i>{date_subtitle}</i>")
    lines.append("")

    if count == 0 or total == 0:
        lines.append(f"<i>{empty_text}</i>")
        return "\n".join(lines)

    lines.append(f"💰 <b>Grand Total:</b> <b>{format_currency(total)}</b> ({count} entries)\n")

    lines.append(f"🏷️ <b>{group_heading}:</b>")
    for grp in groups:
        g_name = grp[label_key]
        g_amt = format_currency(grp["amount"])
        g_pct = grp["percentage"]
        lines.append(f"• <b>{g_name}:</b> {g_amt} ({g_pct}%)")

    lines.append("\n📝 <b>Last Individual Transactions:</b>")
    for tx in recent[:10]:
        time_part = tx["created_at"][5:16]  # MM-DD HH:MM
        tx_amt = format_currency(tx["amount"])
        tx_label = tx[label_key]
        lines.append(f"• <code>{time_part}</code> — <b>{tx_amt}</b> ({tx_label})")

    return "\n".join(lines)


def format_report_message(
    title: str, stats: dict[str, Any], date_subtitle: str = ""
) -> str:
    """Formats the expense statistics according to requirements."""
    return _format_ledger_report_message(
        title=title,
        stats=stats,
        date_subtitle=date_subtitle,
        group_key="categories",
        label_key="category",
        group_heading="Grouped Breakdown by Category",
        empty_text="No expenses recorded for this period.",
    )


def format_income_report_message(
    title: str, stats: dict[str, Any], date_subtitle: str = ""
) -> str:
    """Formats the income statistics."""
    return _format_ledger_report_message(
        title=title,
        stats=stats,
        date_subtitle=date_subtitle,
        group_key="sources",
        label_key="source",
        group_heading="Grouped Breakdown by Source",
        empty_text="No incomes recorded for this period.",
    )


def _resolve_period_range(period: str, label: str) -> tuple[str, str, str, str] | None:
    """Resolve period key into (start_dt, end_dt, title, subtitle)."""
    now = get_now()
    today_str = get_today_str()
    if period in ("today", "day"):
        return f"{today_str} 00:00:00", f"{today_str} 23:59:59", f"Today's {label} Report", today_str
    if period in ("week", "this week", "weekly"):
        week_ago_str = (now - timedelta(days=7)).strftime("%Y-%m-%d")
        return (
            f"{week_ago_str} 00:00:00",
            f"{today_str} 23:59:59",
            f"This Week's {label} Report (Last 7 Days)",
            f"{week_ago_str} to {today_str}",
        )
    if period in ("month", "this month", "this months", "monthly"):
        month_start_str = now.strftime("%Y-%m-01")
        return (
            f"{month_start_str} 00:00:00",
            f"{today_str} 23:59:59",
            f"This Month's {label} Report ({now.strftime('%B %Y')})",
            f"{month_start_str} to {today_str}",
        )
    if period in ("2months", "last 2 months"):
        sixty_days_str = (now - timedelta(days=60)).strftime("%Y-%m-%d")
        return (
            f"{sixty_days_str} 00:00:00",
            f"{today_str} 23:59:59",
            f"Last 2 Months {label} Report (60 Days)",
            f"{sixty_days_str} to {today_str}",
        )
    return None


async def get_period_report_text(db: Database, user_id: int, period: str) -> str:
    """Generates formatted expense report text for today, week, month, or 2months."""
    resolved = _resolve_period_range(period, "Expense")
    if not resolved:
        return "⚠️ Unknown period requested."
    start_dt, end_dt, title, subtitle = resolved
    stats = await db.get_expense_stats_by_period(user_id, start_dt, end_dt)
    return format_report_message(title, stats, subtitle)


async def get_income_period_report_text(db: Database, user_id: int, period: str) -> str:
    """Generates formatted income report text for today, week, month, or 2months."""
    resolved = _resolve_period_range(period, "Income")
    if not resolved:
        return "⚠️ Unknown period requested."
    start_dt, end_dt, title, subtitle = resolved
    stats = await db.get_income_stats_by_period(user_id, start_dt, end_dt)
    return format_income_report_message(title, stats, subtitle)


# =============================================================================
# Undo Callback
# =============================================================================

@router.callback_query(F.data.startswith("del_exp:"))
async def handle_undo_expense(callback: CallbackQuery, db: Database) -> None:
    """Handles the ❌ Undo / Delete inline button for an expense entry."""
    parts = callback.data.split(":")
    if len(parts) != 2 or not parts[1].isdigit():
        await callback.answer("Invalid request.", show_alert=True)
        return

    expense_id = int(parts[1])
    user_id = callback.from_user.id

    # Retrieve info before deletion
    exp = await db.get_expense_by_id(expense_id)
    if not exp or exp.get("user_id") != user_id:
        await callback.answer("⚠️ Expense already deleted or not found.", show_alert=True)
        if callback.message:
            await callback.message.edit_reply_markup(reply_markup=None)
        return

    deleted = await db.delete_expense(expense_id, user_id)
    if deleted:
        today_str = get_today_str()
        new_today_total = await db.get_expenses_sum_for_date(user_id, today_str)
        rem = max(0, settings.DAILY_BUDGET_LIMIT - new_today_total)

        confirm_msg = (
            f"🗑️ <b>Expense Undone & Deleted!</b>\n\n"
            f"Removed: <b>{format_currency(exp['amount'])}</b> ({exp['category']})\n"
            f"Today's New Total: <b>{format_currency(new_today_total)}</b>\n"
            f"Remaining Daily Budget: <b>{format_currency(rem)}</b>"
        )
        if callback.message:
            await callback.message.edit_text(confirm_msg, parse_mode="HTML")
        await callback.answer("Expense deleted.")
    else:
        await callback.answer("Could not delete expense.", show_alert=True)


# =============================================================================
# Expense Reports Menu & Dashboard
# =============================================================================

@router.message(Command("expenses"))
@router.message(F.text.func(lambda t: t and t.strip().lower() in ("💸 expenses", "expenses", "/expenses", "all expenses", "show expenses", "view expenses")))
async def show_expenses_menu(message: Message) -> None:
    """Presents the expense reports menu with filter options."""
    text = (
        "💸 <b>Expenses Dashboard & Reports</b>\n\n"
        "Choose a time period to view the breakdown and transactions, "
        "or export all data to CSV:"
    )
    await message.answer(
        text,
        reply_markup=get_expenses_menu_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("filter_exp:"))
async def handle_expense_filter_callback(callback: CallbackQuery, db: Database) -> None:
    """Handles filter button clicks: today, week, month, 2months."""
    period = callback.data.split(":")[1]
    user_id = callback.from_user.id
    report_text = await get_period_report_text(db, user_id, period)

    # Edit message to show report and keep keyboard for further filtering
    if callback.message:
        await callback.message.edit_text(
            report_text,
            reply_markup=get_expenses_menu_keyboard(),
            parse_mode="HTML",
        )
    await callback.answer()


# =============================================================================
# Natural Text Period Queries (e.g. "this month", "this months", "today")
# =============================================================================

MONTH_QUERIES = {
    "this month", "this months", "month", "monthly", "current month",
    "spent this month", "this month spent", "expenses this month",
    "this month expenses", "overall spent", "all spent", "total spent",
    "how much spent this month", "how much i spent this month",
}
WEEK_QUERIES = {
    "this week", "week", "weekly", "last 7 days", "spent this week",
    "this week spent", "week expenses", "this week expenses",
}
TODAY_QUERIES = {
    "today", "todays", "today's expenses", "spent today", "today spent",
    "today expense", "today expenses",
}

@router.message(
    StateFilter(None),
    F.text.func(lambda t: t and t.strip().lower() in (MONTH_QUERIES | WEEK_QUERIES | TODAY_QUERIES))
)
async def handle_natural_period_query(message: Message, db: Database) -> None:
    """Directly answers user queries like 'this months' or 'today' with the breakdown."""
    text = (message.text or "").strip().lower()
    if text in MONTH_QUERIES:
        period = "month"
    elif text in WEEK_QUERIES:
        period = "week"
    else:
        period = "today"

    report_text = await get_period_report_text(db, message.from_user.id, period)
    await message.answer(
        report_text,
        reply_markup=get_expenses_menu_keyboard(),
        parse_mode="HTML",
    )


# =============================================================================
# Custom /spent Command
# =============================================================================

@router.message(Command("spent"))
async def handle_spent_command(message: Message, db: Database) -> None:
    """
    Custom date or date-range command:
      - /spent YYYY-MM-DD
      - /spent YYYY-MM-DD YYYY-MM-DD
    """
    user_id = message.from_user.id
    args = (message.text or "").strip().split()[1:]

    if not args:
        await message.answer(
            "ℹ️ <b>Usage:</b>\n"
            "• Single date: <code>/spent 2026-11-14</code>\n"
            "• Date range: <code>/spent 2026-11-01 2026-11-14</code>",
            parse_mode="HTML",
        )
        return

    # Case 1: Single Date
    if len(args) == 1:
        date_str = args[0]
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            await message.answer(
                "⚠️ Invalid date format. Please use <code>YYYY-MM-DD</code> (e.g. <code>/spent 2026-11-14</code>).",
                parse_mode="HTML",
            )
            return

        start_dt = f"{date_str} 00:00:00"
        end_dt = f"{date_str} 23:59:59"
        title = f"Expense Report for {date_str}"
        subtitle = date_str

    # Case 2: Date Range
    elif len(args) == 2:
        d1, d2 = args[0], args[1]
        try:
            dt1 = datetime.strptime(d1, "%Y-%m-%d")
            dt2 = datetime.strptime(d2, "%Y-%m-%d")
            if dt1 > dt2:
                d1, d2 = d2, d1
        except ValueError:
            await message.answer(
                "⚠️ Invalid date format. Please use <code>YYYY-MM-DD YYYY-MM-DD</code>.",
                parse_mode="HTML",
            )
            return

        start_dt = f"{d1} 00:00:00"
        end_dt = f"{d2} 23:59:59"
        title = f"Expense Report ({d1} to {d2})"
        subtitle = f"{d1} to {d2}"
    else:
        await message.answer(
            "⚠️ Too many arguments. Use <code>/spent YYYY-MM-DD</code> or <code>/spent YYYY-MM-DD YYYY-MM-DD</code>.",
            parse_mode="HTML",
        )
        return

    stats = await db.get_expense_stats_by_period(user_id, start_dt, end_dt)
    report_text = format_report_message(title, stats, subtitle)
    await message.answer(report_text, parse_mode="HTML")


# =============================================================================
# CSV Export
# =============================================================================

async def _send_ledger_csv(
    event: Message | CallbackQuery,
    entries: list[dict[str, Any]],
    label_col: str,
    label_header: str,
    filename_prefix: str,
    export_title: str,
    empty_label: str,
) -> None:
    """Shared CSV export helper for expenses and incomes."""
    if not entries:
        if isinstance(event, CallbackQuery):
            await event.answer(f"No {empty_label} found.", show_alert=True)
        else:
            await event.answer(f"ℹ️ No {empty_label} found in the database to export.")
        return

    now = get_now()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Timestamp (Asia/Tashkent)", "Amount (UZS)", label_header])

    total_amount = 0
    for entry in entries:
        writer.writerow([
            entry["id"],
            entry["created_at"],
            entry["amount"],
            entry[label_col],
        ])
        total_amount += entry["amount"]

    writer.writerow([])
    writer.writerow(["TOTAL", "", total_amount, ""])

    csv_bytes = output.getvalue().encode("utf-8-sig")
    filename = f"{filename_prefix}_{now.strftime('%Y%m%d_%H%M%S')}.csv"
    input_file = BufferedInputFile(csv_bytes, filename=filename)

    caption = (
        f"📁 <b>{export_title}</b>\n"
        f"• Total Entries: {len(entries)}\n"
        f"• Grand Total: <b>{format_currency(total_amount)}</b>\n"
        f"• Generated: {format_dt(now)} (Asia/Tashkent)"
    )

    if isinstance(event, CallbackQuery):
        await event.answer("Generating CSV...")
        if event.message:
            await event.message.answer_document(
                document=input_file,
                caption=caption,
                parse_mode="HTML",
            )
    else:
        await event.answer_document(
            document=input_file,
            caption=caption,
            parse_mode="HTML",
        )


@router.message(Command("export"))
@router.callback_query(F.data == "export_expenses_csv")
async def handle_export_csv(event: Message | CallbackQuery, db: Database) -> None:
    """Generate and send a CSV file of all logged expenses."""
    expenses = await db.get_all_expenses(event.from_user.id)
    await _send_ledger_csv(
        event=event,
        entries=expenses,
        label_col="category",
        label_header="Category",
        filename_prefix="expenses_export",
        export_title="Expenses Export",
        empty_label="expenses",
    )


@router.message(Command("export_incomes"))
@router.callback_query(F.data == "export_incomes_csv")
async def handle_export_incomes_csv(event: Message | CallbackQuery, db: Database) -> None:
    """Generate and send a CSV file of all logged incomes."""
    incomes = await db.get_all_incomes(event.from_user.id)
    await _send_ledger_csv(
        event=event,
        entries=incomes,
        label_col="source",
        label_header="Source",
        filename_prefix="incomes_export",
        export_title="Incomes Export",
        empty_label="incomes",
    )


# =============================================================================
# Income Tracking: Menu, Filter, Undo & Natural '+ amount source' Logging
# =============================================================================

@router.message(Command("incomes"))
@router.message(F.text.func(lambda t: t and t.strip().lower() in ("💵 incomes", "incomes", "income", "my income", "all incomes", "show incomes", "view incomes")))
async def show_incomes_menu(message: Message) -> None:
    """Presents the income reports menu with filter options."""
    text = (
        "💵 <b>Incomes Dashboard & Reports</b>\n\n"
        "Tip: Send <code>+ 500000 salary</code> or <code>+150k freelance</code> anytime to log income.\n"
        "Choose a time period to view the breakdown or export to CSV:"
    )
    await message.answer(
        text,
        reply_markup=get_incomes_menu_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("filter_inc:"))
async def handle_income_filter_callback(callback: CallbackQuery, db: Database) -> None:
    """Handles income filter button clicks: today, week, month, 2months."""
    period = callback.data.split(":")[1]
    report_text = await get_income_period_report_text(db, callback.from_user.id, period)
    if callback.message:
        await callback.message.edit_text(
            report_text,
            reply_markup=get_incomes_menu_keyboard(),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("del_inc:"))
async def handle_undo_income(callback: CallbackQuery, db: Database) -> None:
    """Handles the ❌ Undo / Delete inline button for an income entry."""
    parts = callback.data.split(":")
    if len(parts) != 2 or not parts[1].isdigit():
        await callback.answer("Invalid request.", show_alert=True)
        return

    income_id = int(parts[1])
    user_id = callback.from_user.id

    inc = await db.get_income_by_id(income_id)
    if not inc or inc.get("user_id") != user_id:
        await callback.answer("⚠️ Income already deleted or not found.", show_alert=True)
        if callback.message:
            await callback.message.edit_reply_markup(reply_markup=None)
        return

    deleted = await db.delete_income(income_id, user_id)
    if deleted:
        today_str = get_today_str()
        new_today_income = await db.get_incomes_sum_for_date(user_id, today_str)
        confirm_msg = (
            f"🗑️ <b>Income Undone & Deleted!</b>\n\n"
            f"Removed: <b>+{format_currency(inc['amount'])}</b> ({inc['source']})\n"
            f"Today's New Income: <b>{format_currency(new_today_income)}</b>"
        )
        if callback.message:
            await callback.message.edit_text(confirm_msg, parse_mode="HTML")
        await callback.answer("Income deleted.")
    else:
        await callback.answer("Could not delete income.", show_alert=True)


@router.message(StateFilter(None), F.text.func(is_income_message))
async def handle_natural_income_logging(message: Message, db: Database) -> None:
    """
    Catches natural text messages starting with '+' and an amount when not in an FSM state.
    Logs income and replies with today's/month's income summary + undo button.
    """
    parsed = parse_income_text(message.text or "")
    if not parsed:
        return

    amount, source = parsed
    user_id = message.from_user.id
    now = get_now()
    created_at = format_dt(now)
    today_str = get_today_str()

    income_id = await db.add_income(
        user_id=user_id,
        amount=amount,
        source=source,
        created_at=created_at,
    )

    today_income = await db.get_incomes_sum_for_date(user_id, today_str)
    month_start = now.strftime("%Y-%m-01 00:00:00")
    today_end = f"{today_str} 23:59:59"
    month_income = await db.get_incomes_sum_by_period(user_id, month_start, today_end)
    month_expenses = await db.get_expenses_sum_by_period(user_id, month_start, today_end)
    net_balance = month_income - month_expenses
    net_sign = "+" if net_balance >= 0 else "-"

    reply_text = "\n".join([
        "✅ <b>Income Logged!</b>",
        f"💵 Amount: <b>+{format_currency(amount)}</b>",
        f"🏷️ Source: <b>{source}</b>",
        f"📈 Today's Income: <b>{format_currency(today_income)}</b>",
        f"📆 This Month's Income: <b>{format_currency(month_income)}</b>",
        f"💰 Monthly Net Balance: <b>{net_sign}{format_currency(abs(net_balance))}</b>",
    ])
    await message.answer(
        reply_text,
        reply_markup=get_income_undo_keyboard(income_id),
        parse_mode="HTML",
    )


# =============================================================================
# Core Feature 1: Natural Text Logging & Budget Alert
# ONLY matches text that starts with a number/expense amount!
# =============================================================================

@router.message(StateFilter(None), F.text.func(is_expense_message))
async def handle_natural_expense_logging(message: Message, db: Database) -> None:
    """
    Catches natural text messages starting with a number when not in an FSM state.
    Logs expense, checks today's 70,000 UZS limit, and replies with confirmation + undo button.
    """
    text = message.text or ""
    parsed = parse_expense_text(text)
    if not parsed:
        return

    amount, category = parsed
    user_id = message.from_user.id
    now = get_now()
    created_at = format_dt(now)
    today_str = get_today_str()

    # 1. Save expense to database
    expense_id = await db.add_expense(
        user_id=user_id,
        amount=amount,
        category=category,
        created_at=created_at,
    )

    # 2. Calculate today's total spending so far
    today_total = await db.get_expenses_sum_for_date(user_id, today_str)
    budget_limit = settings.DAILY_BUDGET_LIMIT

    # 3. Format confirmation reply
    lines = [
        "✅ <b>Expense Logged!</b>",
        f"💸 Amount: <b>{format_currency(amount)}</b>",
        f"🏷️ Category: <b>{category}</b>",
        f"📊 Today's Total: <b>{format_currency(today_total)}</b>",
    ]

    if today_total <= budget_limit:
        remaining = budget_limit - today_total
        lines.append(
            f"🎯 Remaining Daily Budget: <b>{format_currency(remaining)}</b> (out of {format_currency(budget_limit)})"
        )
    else:
        # 70,000 UZS Daily Budget Cap Alert
        over_amount = today_total - budget_limit
        lines.append(
            f"🎯 Remaining Daily Budget: <b>0 UZS</b> (out of {format_currency(budget_limit)})\n\n"
            f"⚠️ <b>BUDGET ALERT: You have exceeded your {format_currency(budget_limit)} daily limit!</b>\n"
            f"Today's total: <b>{format_currency(today_total)}</b> "
            f"(+<b>{format_currency(over_amount)}</b> over limit)."
        )

    reply_text = "\n".join(lines)
    keyboard = get_expense_undo_keyboard(expense_id)

    await message.answer(reply_text, reply_markup=keyboard, parse_mode="HTML")
