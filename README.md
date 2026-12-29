# 📱 Personal Expense, Income, Planner & Memories Telegram Bot

An asynchronous, all-in-one personal productivity & finance assistant built with **Python 3.11+**, **aiogram 3.x**, **APScheduler**, and **aiosqlite / asyncpg (PostgreSQL)**. Configured for **Asia/Tashkent (UTC+5)** and ready for **Render** webhook deployment or local long-polling.

---

## 🌟 Key Features

### 1. 💸 Smart Expense Tracker & Daily Budget Cap
- **Natural Text Logging:** Send messages starting with an amount and optional category (e.g. `45000 Fast food`, `12k taxi`, `12.5к lunch`, `50 000 groceries`, `70k`).
  - Supports `k` / `к` shorthand for thousands (`12k` = `12,000 UZS`).
  - Instant receipt showing amount, category, today's total, and remaining daily budget.
  - **Inline Undo:** One-tap `❌ Undo / Delete` button to revert accidental entries.
- **70,000 UZS Daily Limit Alert:** Automatically alerts you when daily spending crosses `DAILY_BUDGET_LIMIT` (default `70,000 UZS`) and shows how much you are over.
- **Interactive Reports & Natural Queries:**
  - `/expenses` or `💸 Expenses` — Inline filter buttons for **Today**, **This Week** (7 days), **This Month**, and **Last 2 Months** (60 days), with category breakdown percentages and recent transactions.
  - Natural queries like `today`, `this week`, or `this month` work directly in chat.
  - Custom dates: `/spent YYYY-MM-DD` or `/spent YYYY-MM-DD YYYY-MM-DD`.
- **CSV Export:** `/export` or `📥 Export Full CSV` exports your complete expense history.

---

### 2. 💵 Income Tracker & Net Balance
- **Quick `+` Income Logging:** Send any message starting with `+` and an amount (e.g. `+500000 salary`, `+ 150k freelance`, `+12.5к bonus`, `+500k`).
  - Logs amount, source, and timestamp, and replies with today's income, this month's income, and your **Monthly Net Balance** (income minus expenses).
  - **Inline Undo:** Instant `❌ Undo / Delete` button.
- **Interactive Reports & Export:**
  - `/incomes` or `💵 Incomes` — Filter by **Today**, **This Week**, **This Month**, or **Last 2 Months**, with source breakdown percentages.
  - `/export_incomes` — Download your full income history as a `.csv` file.

---

### 3. 📅 Smart Daily Planner & Timed Reminders
- **Smart Free-Text Intake:** Send any plain text task (e.g. `Call dentist`) and choose `⏰ Remind Me` or `📅 Add to Planner`.
- **Flexible Time Parsing:** Understands clock times (`18:30`, `9:15`, `6pm`), relative timers (`in 15m`, `2h`, `1h30m`), and dates (`tomorrow 10:10`, `2026-11-20 14:00`).
- **Commands:**
  - `/plan` or `📅 My Planner` — Interactive numbered dashboard for Today & Tomorrow's tasks (mark done, add tasks, set alerts, delete tasks).
  - `/plan_tomorrow` — Multi-line or multi-message planning for tomorrow.
  - `/todo [text]` or `➕ Quick Todo` — Add a quick task for today.
  - `/remind [time] [text]` & `/in [duration] [text]` — Schedule exact or relative alerts.
- **Interactive Alerts & Persistence:**
  - Reminders fire with `✅ Done`, `💤 +15 min`, and `💤 +1 hour` snooze buttons.
  - All reminders are persisted in the database, restored on startup, and any overdue reminders missed during downtime are flushed automatically.

---

### 4. 🔄 Automated Daily Loop & ✨ Daily Wishes
- **🌅 09:00 Morning Briefing:**
  - Opens with a **fresh, non-repeating Morning Wish & Motivation** to boost your mood.
  - Lists today's planned tasks with `✅ Mark Done` buttons, today's scheduled reminders, and yesterday's spending vs. your daily limit.
- **🌙 21:00 Nightly Planning Prompt:**
  - Delivers a **fresh, non-repeating Evening Wish & Reflection** and prompts you with `📝 Write Tomorrow's Plan`.
- **45-Day Non-Repeating Rotation + `/wish`:**
  - Curated pools of 45 morning wishes and 45 evening wishes cycle without repeating back-to-back.
  - Send `/wish` anytime for an instant motivational wish.

---

### 5. 🎞️ Memories Vault
- **Album Grouping:** Store photos, videos, video notes, and media documents grouped by trip or event title (e.g. `Dubai`, `Turkey`) with case-insensitive title merging.
- **Zero File-Storage Cost:** Media stays on Telegram's cloud via `file_id`.
- **Upload & Replay:**
  - Drop any photo/video directly in chat to save it with a title & description, or use guided batch upload from `/memories` (`🎞️ Memories`).
  - Tap any album button to replay all saved media with captions, search by keyword, or delete individual items/albums.

---

### 6. 📊 Instant Summary & 🔒 Security
- **`📊 Today's Summary`:** One-tap overview of today's income, spending, remaining budget, completed/pending tasks, and next upcoming reminder.
- **Single-Admin Security:** `AdminMiddleware` locks the bot to `ADMIN_USER_ID`, dropping unauthorized users with `⛔ Access Denied` and ignoring bot/service noise.
- **Dual Database & Cloud Persistence:** Supports **PostgreSQL** (`DATABASE_URL` via `asyncpg`) or **SQLite** (`aiosqlite`) with `CloudSyncManager` backup/restore and `/ping` keep-alive for Render.

---

## 📁 Project Architecture

```text
telegram_planner_bot/
├── .env.example              # Environment variables template
├── render.yaml               # Render Web Service deployment config
├── requirements.txt          # Python dependencies
├── config.py                 # Settings, Asia/Tashkent helpers, currency formatting
├── database.py               # Async dual SQLite / PostgreSQL manager
├── cloud_sync.py             # Telegram cloud backup/restore for SQLite
├── wishes.py                 # 45 morning + 45 night non-repeating wishes
├── keyboards.py              # Reply & Inline keyboard builders
├── middlewares.py            # AdminMiddleware (single-user access control)
├── scheduler.py              # APScheduler jobs (09:00, 21:00 & timed reminders)
├── handlers/
│   ├── __init__.py           # Router aggregation
│   ├── common.py             # /start, /help, /wish, /cancel, Today's Summary
│   ├── expenses.py           # Expenses, +Incomes, 70k alert, reports, CSV export
│   ├── memories.py           # Memories Vault (albums, upload, replay, search)
│   └── planner.py            # Smart intake, /plan, /todo, /remind, /in
├── main.py                   # Webhook / polling entry point & keep-alive loop
├── test_bot.py               # Unit tests (parsers, reports, middleware, wishes)
├── test_cloud_sync.py        # CloudSyncManager tests
└── test_database_async.py    # Async database tests
```

---

## 🚀 Setup & Installation

### 1. Clone & Create Virtual Environment
```bash
git clone https://github.com/Abduvaliyevabdulaziz/telegram-planner-bot.git
cd telegram-planner-bot

python -m venv venv
# Windows:
venv\Scripts\activate
# Linux / macOS:
source venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure `.env`
Copy `.env.example` to `.env` and fill in your values:
```ini
BOT_TOKEN=123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ_123456
ADMIN_USER_ID=123456789
DAILY_BUDGET_LIMIT=70000

# Optional: PostgreSQL connection string (falls back to local SQLite if empty)
DATABASE_URL=

# Optional: Schedule hours in Asia/Tashkent (UTC+5)
EVENING_PLAN_HOUR=21
EVENING_PLAN_MINUTE=0
MORNING_BRIEF_HOUR=9
MORNING_BRIEF_MINUTE=0
```

### 4. Run Locally & Run Tests
```bash
# Run the bot (auto-selects long-polling locally, webhook on Render)
python main.py

# Run the test suite
python -m unittest test_bot.py test_cloud_sync.py test_database_async.py
```

---

## 💬 Usage Cheat Sheet

| Feature | Input / Command | Description |
|---|---|---|
| **Quick Expense** | `45000 lunch` / `12k taxi` | Logs expense & checks 70,000 UZS daily limit |
| **Quick Income** | `+500000 salary` / `+ 150k freelance` | Logs earned income & shows monthly net balance |
| **Expense Reports** | `/expenses` or `💸 Expenses` | Filter by Today, Week, Month, or Last 2 Months |
| **Income Reports** | `/incomes` or `💵 Incomes` | Filter incomes & view source breakdown |
| **Date Spending** | `/spent YYYY-MM-DD [YYYY-MM-DD]` | Expense breakdown for a date or range |
| **CSV Exports** | `/export` / `/export_incomes` | Download full expenses or incomes as `.csv` |
| **Daily Planner** | `/plan` or `📅 My Planner` | Interactive Today & Tomorrow task dashboard |
| **Quick To-Do** | `/todo Buy groceries` | Adds a task to today's list |
| **Timed Reminder** | `/remind 18:30 Call client` | Schedules alert (or tomorrow if time passed) |
| **Relative Timer** | `/in 45m Check oven` | Schedules alert in `45m`, `2h`, `1h30m`, etc. |
| **Tomorrow's Plan** | `/plan_tomorrow` | Multi-line interactive planning for tomorrow |
| **Memories Vault** | `/memories` or `🎞️ Memories` | Browse, search, upload, and replay saved media |
| **Daily Wish** | `/wish` | Get an instant motivational wish anytime |
| **Today's Summary** | `📊 Today's Summary` | Overview of income, spending, tasks & next alert |
| **Cancel** | `/cancel` | Exit any active input flow |
