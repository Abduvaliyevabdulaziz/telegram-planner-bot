"""
Inline and Reply Keyboard builders for the Telegram Bot.
"""
from __future__ import annotations

from typing import Any
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder


def get_main_reply_keyboard() -> ReplyKeyboardMarkup:
    """Persistent main menu reply keyboard."""
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="💸 Expenses"),
        KeyboardButton(text="📅 My Planner"),
    )
    builder.row(
        KeyboardButton(text="➕ Quick Todo"),
        KeyboardButton(text="📊 Today's Summary"),
    )
    builder.row(
        KeyboardButton(text="🎞️ Memories"),
        KeyboardButton(text="💵 Incomes"),
    )
    return builder.as_markup(resize_keyboard=True)


def get_expense_undo_keyboard(expense_id: int) -> InlineKeyboardMarkup:
    """Inline button to undo/delete a newly logged expense."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="❌ Undo / Delete",
        callback_data=f"del_exp:{expense_id}",
    )
    return builder.as_markup()


def get_income_undo_keyboard(income_id: int) -> InlineKeyboardMarkup:
    """Inline button to undo/delete a newly logged income."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="❌ Undo / Delete",
        callback_data=f"del_inc:{income_id}",
    )
    return builder.as_markup()


def _build_period_menu_keyboard(filter_prefix: str, export_callback: str) -> InlineKeyboardMarkup:
    """Build an inline keyboard for period filtering and CSV export."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📅 Today", callback_data=f"{filter_prefix}:today"),
        InlineKeyboardButton(text="🗓️ This Week", callback_data=f"{filter_prefix}:week"),
    )
    builder.row(
        InlineKeyboardButton(text="📆 This Month", callback_data=f"{filter_prefix}:month"),
        InlineKeyboardButton(text="📊 Last 2 Months", callback_data=f"{filter_prefix}:2months"),
    )
    builder.row(
        InlineKeyboardButton(text="📥 Export Full CSV", callback_data=export_callback),
    )
    return builder.as_markup()


def get_expenses_menu_keyboard() -> InlineKeyboardMarkup:
    """Inline keyboard for expense report filtering and CSV export."""
    return _build_period_menu_keyboard("filter_exp", "export_expenses_csv")


def get_incomes_menu_keyboard() -> InlineKeyboardMarkup:
    """Inline keyboard for income report filtering and CSV export."""
    return _build_period_menu_keyboard("filter_inc", "export_incomes_csv")


def get_night_plan_prompt_keyboard() -> InlineKeyboardMarkup:
    """Inline button for the 21:00 evening planning prompt."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="📝 Write Tomorrow's Plan",
        callback_data="start_night_plan",
    )
    return builder.as_markup()


def get_night_plan_active_keyboard() -> InlineKeyboardMarkup:
    """Inline keyboard shown while writing tomorrow's plan."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Save Plan", callback_data="finish_night_plan"),
        InlineKeyboardButton(text="❌ Cancel", callback_data="cancel_night_plan"),
    )
    return builder.as_markup()


def get_reminder_alert_keyboard(task_id: int) -> InlineKeyboardMarkup:
    """Interactive snooze and complete keyboard for timed alerts."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Done", callback_data=f"done_task:{task_id}"),
    )
    builder.row(
        InlineKeyboardButton(text="💤 +15 min", callback_data=f"snooze_task:{task_id}:15"),
        InlineKeyboardButton(text="💤 +1 hour", callback_data=f"snooze_task:{task_id}:60"),
    )
    return builder.as_markup()


def get_morning_briefing_keyboard(today_tasks: list[dict[str, Any]]) -> InlineKeyboardMarkup:
    """Interactive buttons for uncompleted tasks in the morning briefing."""
    builder = InlineKeyboardBuilder()
    for task in today_tasks:
        if task.get("is_completed", 0) == 0:
            tid = task["id"]
            short_text = task["task_text"][:25]
            builder.row(
                InlineKeyboardButton(
                    text=f"✅ Mark Done: {short_text}",
                    callback_data=f"done_task:{tid}",
                )
            )
    builder.row(
        InlineKeyboardButton(text="📅 Open Full Planner", callback_data="refresh_planner"),
    )
    return builder.as_markup()


def get_intake_choice_keyboard() -> InlineKeyboardMarkup:
    """Prompt user to choose between Remind Me or Add to Planner for entered text."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="⏰ Remind Me", callback_data="intake:remind"),
        InlineKeyboardButton(text="📅 Add to Planner", callback_data="intake:add"),
    )
    builder.row(
        InlineKeyboardButton(text="❌ Cancel", callback_data="intake:cancel"),
    )
    return builder.as_markup()


def get_quick_reminder_keyboard() -> InlineKeyboardMarkup:
    """Interactive quick options for scheduling a reminder."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="⏱️ In 15 min", callback_data="quick_remind:15m"),
        InlineKeyboardButton(text="⏱️ In 30 min", callback_data="quick_remind:30m"),
        InlineKeyboardButton(text="⏱️ In 1 hour", callback_data="quick_remind:1h"),
    )
    builder.row(
        InlineKeyboardButton(text="⏱️ In 2 hours", callback_data="quick_remind:2h"),
        InlineKeyboardButton(text="🌆 Tonight 20:00", callback_data="quick_remind:tonight_20"),
    )
    builder.row(
        InlineKeyboardButton(text="🌅 Tomorrow 09:00", callback_data="quick_remind:tomorrow_9"),
        InlineKeyboardButton(text="❌ Cancel", callback_data="intake:cancel"),
    )
    return builder.as_markup()


def get_planner_dashboard_keyboard(
    today_tasks: list[dict[str, Any]], tomorrow_tasks: list[dict[str, Any]]
) -> InlineKeyboardMarkup:
    """
    Interactive keyboard for the main planner dashboard.
    Uses numbered buttons so long task texts never get truncated on buttons.
    """
    builder = InlineKeyboardBuilder()

    # Quick toggle buttons for pending tasks today: [ ✅ #1 ] [ ✅ #2 ]
    done_buttons: list[InlineKeyboardButton] = []
    for idx, task in enumerate(today_tasks, start=1):
        if task.get("is_completed", 0) == 0:
            tid = task["id"]
            done_buttons.append(
                InlineKeyboardButton(
                    text=f"✅ #{idx} Done",
                    callback_data=f"done_task:{tid}",
                )
            )

    # Place done buttons 2 per row
    for i in range(0, len(done_buttons), 2):
        builder.row(*done_buttons[i : i + 2])

    # Core action buttons
    builder.row(
        InlineKeyboardButton(text="➕ Add Task", callback_data="action:add_today"),
        InlineKeyboardButton(text="⏰ Set Alert", callback_data="action:alert_menu"),
    )
    builder.row(
        InlineKeyboardButton(text="🗑️ Delete Task", callback_data="action:delete_menu"),
        InlineKeyboardButton(text="🔮 Tomorrow's Plan", callback_data="action:add_tomorrow"),
    )
    builder.row(
        InlineKeyboardButton(text="🔄 Refresh", callback_data="refresh_planner"),
    )
    return builder.as_markup()


def get_task_alert_selection_keyboard(tasks: list[dict[str, Any]]) -> InlineKeyboardMarkup:
    """Inline keyboard listing tasks to set an alert for, numbered cleanly."""
    builder = InlineKeyboardBuilder()
    alert_buttons: list[InlineKeyboardButton] = []
    for idx, task in enumerate(tasks, start=1):
        tid = task["id"]
        has_rem = "⏰" if task.get("remind_at") else "🔔"
        alert_buttons.append(
            InlineKeyboardButton(
                text=f"{has_rem} Set #{idx}",
                callback_data=f"set_alert_task:{tid}",
            )
        )
    for i in range(0, len(alert_buttons), 2):
        builder.row(*alert_buttons[i : i + 2])

    builder.row(
        InlineKeyboardButton(text="🔙 Back to Planner", callback_data="refresh_planner")
    )
    return builder.as_markup()


def get_task_delete_keyboard(tasks: list[dict[str, Any]]) -> InlineKeyboardMarkup:
    """Inline keyboard listing tasks available for deletion, numbered cleanly."""
    builder = InlineKeyboardBuilder()
    del_buttons: list[InlineKeyboardButton] = []
    for idx, task in enumerate(tasks, start=1):
        tid = task["id"]
        status = "✅" if task.get("is_completed", 0) == 1 else "⬜"
        del_buttons.append(
            InlineKeyboardButton(
                text=f"🗑️ Delete #{idx} ({status})",
                callback_data=f"del_task:{tid}",
            )
        )
    for i in range(0, len(del_buttons), 2):
        builder.row(*del_buttons[i : i + 2])

    builder.row(
        InlineKeyboardButton(text="🔙 Back to Planner", callback_data="refresh_planner")
    )
    return builder.as_markup()


def get_memories_albums_keyboard(albums: list[dict[str, Any]]) -> InlineKeyboardMarkup:
    """Inline keyboard displaying all memory titles (e.g. Dubai, Turkey) + actions."""
    builder = InlineKeyboardBuilder()
    for album in albums:
        album_id = album["album_id"]
        title = album["title"]
        count = album["item_count"]
        builder.row(
            InlineKeyboardButton(
                text=f"📁 {title} ({count})",
                callback_data=f"mem_album:{album_id}",
            )
        )

    builder.row(
        InlineKeyboardButton(text="➕ Add Memory", callback_data="mem_add"),
        InlineKeyboardButton(text="🔍 Search", callback_data="mem_search"),
    )
    if albums:
        builder.row(
            InlineKeyboardButton(text="🗑️ Delete Album", callback_data="mem_del_menu"),
        )
    return builder.as_markup()


def get_memory_album_actions_keyboard(album_id: int) -> InlineKeyboardMarkup:
    """Footer actions shown after sending all videos/photos for a memory title."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="➕ Add More Here", callback_data=f"mem_add_to:{album_id}"),
        InlineKeyboardButton(text="🗑️ Manage / Delete", callback_data=f"mem_manage:{album_id}"),
    )
    builder.row(
        InlineKeyboardButton(text="🎞️ All Memories", callback_data="mem_home"),
    )
    return builder.as_markup()


def get_memory_pick_title_keyboard(
    albums: list[dict[str, Any]],
    cancel_callback: str = "mem_cancel",
) -> InlineKeyboardMarkup:
    """Quick selection of existing memory titles when saving a new video/photo."""
    builder = InlineKeyboardBuilder()
    for album in albums[:12]:
        builder.row(
            InlineKeyboardButton(
                text=f"📁 {album['title']} ({album['item_count']})",
                callback_data=f"mem_pick_title:{album['album_id']}",
            )
        )
    builder.row(
        InlineKeyboardButton(text="❌ Cancel", callback_data=cancel_callback),
    )
    return builder.as_markup()


def get_memory_upload_done_keyboard(album_id: int | None = None) -> InlineKeyboardMarkup:
    """Shown while user is uploading videos into a memory title."""
    builder = InlineKeyboardBuilder()
    if album_id is not None:
        builder.row(
            InlineKeyboardButton(text="🎞️ View This Memory", callback_data=f"mem_album:{album_id}"),
        )
    builder.row(
        InlineKeyboardButton(text="✅ Done", callback_data="mem_home"),
    )
    return builder.as_markup()


def get_memory_skip_desc_keyboard() -> InlineKeyboardMarkup:
    """Allows saving a memory without typing a description."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="⏭️ Save Without Description", callback_data="mem_skip_desc"),
        InlineKeyboardButton(text="❌ Cancel", callback_data="mem_cancel"),
    )
    return builder.as_markup()


def get_memory_manage_items_keyboard(
    items: list[dict[str, Any]],
    album_id: int,
) -> InlineKeyboardMarkup:
    """Buttons to delete individual memories inside an album or delete the whole album."""
    builder = InlineKeyboardBuilder()
    del_buttons: list[InlineKeyboardButton] = []
    for idx, item in enumerate(items, start=1):
        icon = "🎥" if item["media_type"] in ("video", "video_note") else "🖼️"
        del_buttons.append(
            InlineKeyboardButton(
                text=f"🗑️ #{idx} {icon}",
                callback_data=f"mem_del_item:{item['id']}:{album_id}",
            )
        )
    for i in range(0, len(del_buttons), 2):
        builder.row(*del_buttons[i : i + 2])

    builder.row(
        InlineKeyboardButton(text="⚠️ Delete Entire Album", callback_data=f"mem_del_album:{album_id}"),
    )
    builder.row(
        InlineKeyboardButton(text="🔙 Back", callback_data=f"mem_album:{album_id}"),
        InlineKeyboardButton(text="🎞️ All Memories", callback_data="mem_home"),
    )
    return builder.as_markup()


def get_memory_delete_albums_keyboard(albums: list[dict[str, Any]]) -> InlineKeyboardMarkup:
    """Menu to delete a whole memory title/album."""
    builder = InlineKeyboardBuilder()
    for album in albums:
        builder.row(
            InlineKeyboardButton(
                text=f"🗑️ Delete {album['title']} ({album['item_count']})",
                callback_data=f"mem_del_album:{album['album_id']}",
            )
        )
    builder.row(
        InlineKeyboardButton(text="🔙 Back to Memories", callback_data="mem_home"),
    )
    return builder.as_markup()
