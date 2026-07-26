import os
import json
import shutil
import tempfile
import unittest
import storage as st


class TestFileIO(unittest.TestCase):

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.original_file = st.TASKS_FILE
        self.original_backup = st.BACKUP_FILE
        st.TASKS_FILE = os.path.join(self.tmp_dir, "tasks.txt")
        st.BACKUP_FILE = os.path.join(self.tmp_dir, "tasks.bak.txt")

    def tearDown(self):
        st.TASKS_FILE = self.original_file
        st.BACKUP_FILE = self.original_backup
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_file_created_on_first_load(self):
        tasks, err = st.load_tasks()
        self.assertIsNone(err)
        self.assertTrue(os.path.exists(st.TASKS_FILE))

    def test_create_task_writes_to_file(self):
        task, err = st.create_task("Buy groceries", "Milk and eggs", "medium", "2025-08-01")
        self.assertIsNone(err)
        self.assertIsNotNone(task)
        self.assertTrue(os.path.exists(st.TASKS_FILE))
        with open(st.TASKS_FILE, "r") as f:
            lines = [l.strip() for l in f if l.strip()]
        self.assertEqual(len(lines), 1)
        parsed = json.loads(lines[0])
        self.assertEqual(parsed["title"], "Buy groceries")

    def test_multiple_tasks_persist(self):
        st.create_task("Task A", "", "high", "")
        st.create_task("Task B", "", "low", "")
        st.create_task("Task C", "", "medium", "")
        tasks, err = st.load_tasks()
        self.assertIsNone(err)
        self.assertEqual(len(tasks), 3)

    def test_persistence_across_reload(self):
        task, _ = st.create_task("Persistent task", "Should survive reload", "high", "2025-09-01")
        task_id = task["id"]
        tasks, err = st.load_tasks()
        self.assertIsNone(err)
        ids = [t["id"] for t in tasks]
        self.assertIn(task_id, ids)

    def test_update_task_persists(self):
        task, _ = st.create_task("Original title", "", "low", "")
        task_id = task["id"]
        updated, err = st.update_task(task_id, {"title": "Updated title", "status": "completed"})
        self.assertIsNone(err)
        loaded, _ = st.read_task(task_id)
        self.assertEqual(loaded["title"], "Updated title")
        self.assertEqual(loaded["status"], "completed")

    def test_delete_task_removes_from_file(self):
        task, _ = st.create_task("To delete", "", "medium", "")
        task_id = task["id"]
        ok, err = st.delete_task(task_id)
        self.assertTrue(ok)
        self.assertIsNone(err)
        tasks, _ = st.load_tasks()
        ids = [t["id"] for t in tasks]
        self.assertNotIn(task_id, ids)

    def test_delete_nonexistent_returns_error(self):
        ok, err = st.delete_task("nonexistent-id")
        self.assertFalse(ok)
        self.assertEqual(err, "Task not found.")

    def test_update_nonexistent_returns_error(self):
        task, err = st.update_task("nonexistent-id", {"title": "X"})
        self.assertIsNone(task)
        self.assertEqual(err, "Task not found.")

    def test_read_nonexistent_returns_error(self):
        task, err = st.read_task("nonexistent-id")
        self.assertIsNone(task)
        self.assertEqual(err, "Task not found.")

    def test_filter_by_status(self):
        st.create_task("Pending task", "", "low", "")
        t2, _ = st.create_task("Done task", "", "high", "")
        st.update_task(t2["id"], {"status": "completed"})
        pending, _ = st.read_tasks(status_filter="pending")
        completed, _ = st.read_tasks(status_filter="completed")
        self.assertEqual(len(pending), 1)
        self.assertEqual(len(completed), 1)

    def test_filter_by_priority(self):
        st.create_task("High prio", "", "high", "")
        st.create_task("Low prio", "", "low", "")
        high, _ = st.read_tasks(priority_filter="high")
        self.assertEqual(len(high), 1)
        self.assertEqual(high[0]["priority"], "high")

    def test_search_tasks(self):
        st.create_task("Buy milk", "From the store", "low", "")
        st.create_task("Call dentist", "Monday appointment", "medium", "")
        results, _ = st.read_tasks(search="milk")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Buy milk")

    def test_backup_created_on_save(self):
        st.create_task("First task", "", "medium", "")
        st.create_task("Second task", "", "high", "")
        self.assertTrue(os.path.exists(st.BACKUP_FILE))

    def test_backup_and_restore(self):
        st.create_task("Good task", "", "medium", "")
        st.create_task("Second task", "", "high", "")
        shutil.copy2(st.TASKS_FILE, st.BACKUP_FILE)
        tasks_before, _ = st.load_tasks()
        st.create_task("Third task — simulate corruption", "", "low", "")
        shutil.copy2(st.BACKUP_FILE, st.TASKS_FILE)
        tasks_after, _ = st.load_tasks()
        self.assertEqual(len(tasks_before), len(tasks_after))

    def test_stats_accuracy(self):
        st.create_task("T1", "", "high", "")
        t2, _ = st.create_task("T2", "", "medium", "")
        t3, _ = st.create_task("T3", "", "low", "")
        st.update_task(t2["id"], {"status": "in_progress"})
        st.update_task(t3["id"], {"status": "completed"})
        stats, err = st.get_stats()
        self.assertIsNone(err)
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["pending"], 1)
        self.assertEqual(stats["in_progress"], 1)
        self.assertEqual(stats["completed"], 1)
        self.assertEqual(stats["high"], 1)

    def test_corrupted_line_skipped(self):
        st.create_task("Valid task", "", "medium", "")
        with open(st.TASKS_FILE, "a") as f:
            f.write("NOT VALID JSON{{{{{\n")
        tasks, err = st.load_tasks()
        self.assertIsNone(err)
        valid = [t for t in tasks if isinstance(t, dict) and "title" in t]
        self.assertEqual(len(valid), 1)

    def test_empty_file_returns_empty_list(self):
        open(st.TASKS_FILE, "w").close()
        tasks, err = st.load_tasks()
        self.assertIsNone(err)
        self.assertEqual(tasks, [])

    def test_atomic_write_no_tmp_left(self):
        st.create_task("Atomic write test", "", "high", "")
        tmp = st.TASKS_FILE + ".tmp"
        self.assertFalse(os.path.exists(tmp))

    def test_unicode_persists(self):
        task, err = st.create_task("タスク — résumé", "日本語テスト", "medium", "")
        self.assertIsNone(err)
        loaded, _ = st.read_task(task["id"])
        self.assertEqual(loaded["title"], "タスク — résumé")
        self.assertEqual(loaded["description"], "日本語テスト")

    def test_full_crud_cycle(self):
        task, err = st.create_task("Full cycle", "Testing CRUD", "high", "2025-12-01")
        self.assertIsNone(err)
        tid = task["id"]

        loaded, err = st.read_task(tid)
        self.assertIsNone(err)
        self.assertEqual(loaded["title"], "Full cycle")

        updated, err = st.update_task(tid, {"title": "Full cycle updated", "status": "in_progress"})
        self.assertIsNone(err)
        self.assertEqual(updated["status"], "in_progress")

        loaded2, _ = st.read_task(tid)
        self.assertEqual(loaded2["title"], "Full cycle updated")

        ok, err = st.delete_task(tid)
        self.assertTrue(ok)
        self.assertIsNone(err)

        gone, err = st.read_task(tid)
        self.assertIsNone(gone)
        self.assertEqual(err, "Task not found.")


if __name__ == "__main__":
    unittest.main(verbosity=2)
