"""
Async Database Integration Test with real aiosqlite.
"""
import asyncio
import os
import unittest
from pathlib import Path
from database import Database

TEST_DB_PATH = Path("test_async_integration.db")


class TestAsyncDatabase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        if TEST_DB_PATH.exists():
            TEST_DB_PATH.unlink()
        self.db = Database(TEST_DB_PATH)
        await self.db.init_db()

    async def asyncTearDown(self):
        if TEST_DB_PATH.exists():
            TEST_DB_PATH.unlink()

    async def test_full_database_lifecycle(self):
        user_id = 12345
        today = "2026-11-14"

        # 1. Expenses: Add expense
        exp1_id = await self.db.add_expense(
            user_id, 45000, "Fast food", f"{today} 13:00:00"
        )
        self.assertGreater(exp1_id, 0)

        exp2_id = await self.db.add_expense(
            user_id, 30000, "taxi", f"{today} 15:30:00"
        )
        self.assertGreater(exp2_id, 0)

        # 2. Check today's sum (45000 + 30000 = 75000 UZS)
        today_total = await self.db.get_expenses_sum_for_date(user_id, today)
        self.assertEqual(today_total, 75000)

        # 3. Stats & Breakdown
        stats = await self.db.get_expense_stats_by_period(
            user_id, f"{today} 00:00:00", f"{today} 23:59:59"
        )
        self.assertEqual(stats["total"], 75000)
        self.assertEqual(stats["count"], 2)
        self.assertEqual(len(stats["categories"]), 2)
        self.assertEqual(stats["categories"][0]["category"], "Fast food")
        self.assertEqual(stats["categories"][0]["amount"], 45000)
        self.assertEqual(stats["categories"][0]["percentage"], 60.0)

        # 4. Undo / Delete
        deleted = await self.db.delete_expense(exp2_id, user_id)
        self.assertTrue(deleted)
        new_total = await self.db.get_expenses_sum_for_date(user_id, today)
        self.assertEqual(new_total, 45000)

        # 5. Tasks: Batch add tomorrow's tasks (21:00 evening loop)
        tomorrow = "2026-11-15"
        task_texts = ["Review sprint backlog", "Call client", "Hit the gym"]
        task_ids = await self.db.add_multiple_tasks(user_id, task_texts, tomorrow)
        self.assertEqual(len(task_ids), 3)

        tasks = await self.db.get_tasks_for_date(user_id, tomorrow)
        self.assertEqual(len(tasks), 3)
        self.assertEqual(tasks[0]["task_text"], "Review sprint backlog")
        self.assertEqual(tasks[0]["is_completed"], 0)

        # 6. Mark task done
        marked = await self.db.mark_task_completed(task_ids[0], user_id)
        self.assertTrue(marked)
        updated_tasks = await self.db.get_tasks_for_date(user_id, tomorrow)
        completed_task = next(t for t in updated_tasks if t["id"] == task_ids[0])
        self.assertEqual(completed_task["is_completed"], 1)

        # 7. Timed Reminders & Snooze
        remind_time = f"{tomorrow} 18:30:00"
        remind_id = await self.db.add_task(
            user_id, "Prepare dinner", tomorrow, remind_time
        )
        all_reminders = await self.db.get_all_active_future_reminders()
        self.assertEqual(len(all_reminders), 1)
        self.assertEqual(all_reminders[0]["task_text"], "Prepare dinner")

        # Snooze +15 minutes
        snoozed_time = f"{tomorrow} 18:45:00"
        snoozed = await self.db.reschedule_reminder(remind_id, snoozed_time)
        self.assertTrue(snoozed)

        task_after_snooze = await self.db.get_task_by_id(remind_id)
        self.assertEqual(task_after_snooze["remind_at"], snoozed_time)

    async def test_rollover_uncompleted_tasks(self):
        user_id = 999
        yesterday = "2026-11-13"
        today = "2026-11-14"

        # Add uncompleted task for yesterday
        task_id = await self.db.add_task(user_id, "Old uncompleted task", yesterday)
        # Add completed task for yesterday
        completed_id = await self.db.add_task(user_id, "Old completed task", yesterday)
        await self.db.mark_task_completed(completed_id, user_id)

        # Roll over
        count = await self.db.rollover_uncompleted_tasks(user_id, today)
        self.assertEqual(count, 1)

        # Verify task is now on today's list
        today_tasks = await self.db.get_tasks_for_date(user_id, today)
        self.assertEqual(len(today_tasks), 1)
        self.assertEqual(today_tasks[0]["task_text"], "Old uncompleted task")

        # Verify completed task remained on yesterday
        yesterday_tasks = await self.db.get_tasks_for_date(user_id, yesterday)
        self.assertEqual(len(yesterday_tasks), 1)
        self.assertEqual(yesterday_tasks[0]["task_text"], "Old completed task")

    async def test_memories_lifecycle(self):
        user_id = 777

        # 1. Add memories under Dubai (different casing merges cleanly) and Turkey
        m1 = await self.db.add_memory(
            user_id=user_id,
            title="Dubai",
            media_type="video",
            file_id="vid_dubai_1",
            description="Burj Khalifa fountain night show",
            created_at="2026-12-10 20:00:00",
        )
        m2 = await self.db.add_memory(
            user_id=user_id,
            title="dubai",
            media_type="video",
            file_id="vid_dubai_2",
            description="Desert safari sunset",
            created_at="2026-12-11 18:00:00",
        )
        m3 = await self.db.add_memory(
            user_id=user_id,
            title="Turkey",
            media_type="video",
            file_id="vid_turkey_1",
            description="Istanbul Bosphorus ferry",
            created_at="2026-12-12 12:00:00",
        )
        self.assertGreater(m1, 0)
        self.assertGreater(m2, 0)
        self.assertGreater(m3, 0)

        # 2. Verify albums grouped properly (2 titles: Turkey, Dubai)
        albums = await self.db.get_memory_albums(user_id)
        self.assertEqual(len(albums), 2)
        album_map = {a["title"]: a for a in albums}
        self.assertIn("Dubai", album_map)
        self.assertIn("Turkey", album_map)
        self.assertEqual(album_map["Dubai"]["item_count"], 2)
        self.assertEqual(album_map["Turkey"]["item_count"], 1)

        # 3. Verify opening Dubai album fetches both videos in chronological order
        dubai_items = await self.db.get_memories_by_title(user_id, "Dubai")
        self.assertEqual(len(dubai_items), 2)
        self.assertEqual(dubai_items[0]["file_id"], "vid_dubai_1")
        self.assertEqual(dubai_items[1]["file_id"], "vid_dubai_2")

        # 4. Search across title and description
        search_res = await self.db.search_memories(user_id, "fountain")
        self.assertEqual(len(search_res), 1)
        self.assertEqual(search_res[0]["title"], "Dubai")

        # 5. Delete single item and delete album
        deleted_one = await self.db.delete_memory(m1, user_id)
        self.assertTrue(deleted_one)
        self.assertEqual(len(await self.db.get_memories_by_title(user_id, "Dubai")), 1)

        deleted_album_count = await self.db.delete_memory_album(user_id, "Dubai")
        self.assertEqual(deleted_album_count, 1)
        self.assertEqual(len(await self.db.get_memory_albums(user_id)), 1)

    async def test_incomes_lifecycle(self):
        user_id = 555
        today = "2026-12-27"

        inc1_id = await self.db.add_income(user_id, 500000, "salary", f"{today} 10:00:00")
        inc2_id = await self.db.add_income(user_id, 150000, "freelance", f"{today} 14:00:00")
        self.assertGreater(inc1_id, 0)
        self.assertGreater(inc2_id, 0)

        today_income = await self.db.get_incomes_sum_for_date(user_id, today)
        self.assertEqual(today_income, 650000)

        stats = await self.db.get_income_stats_by_period(
            user_id, f"{today} 00:00:00", f"{today} 23:59:59"
        )
        self.assertEqual(stats["total"], 650000)
        self.assertEqual(stats["count"], 2)
        self.assertEqual(stats["sources"][0]["source"], "salary")
        self.assertEqual(stats["sources"][0]["amount"], 500000)

        all_incomes = await self.db.get_all_incomes(user_id)
        self.assertEqual(len(all_incomes), 2)

        deleted = await self.db.delete_income(inc2_id, user_id)
        self.assertTrue(deleted)
        self.assertEqual(await self.db.get_incomes_sum_for_date(user_id, today), 500000)


if __name__ == "__main__":
    unittest.main()
