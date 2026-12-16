from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app.cache import Cache, recognition_key
from app.tasks import Task


class CacheTests(unittest.TestCase):
    def test_manual_override_survives_cache_clear_and_can_be_removed(self):
        from app.exam import corrected_exam, entries, parse_exam
        with tempfile.TemporaryDirectory() as folder:
            cache = Cache(Path(folder))
            cache.correct("audio", "Q1", 0)
            cache.clear()
            reopened = Cache(Path(folder))
            automatic = parse_exam([])
            result = corrected_exam(automatic, reopened.corrections("audio"))
            self.assertEqual(list(entries(result))[1]["ranges"], [{"start": 0, "end": 0}])
            self.assertEqual(list(entries(automatic))[1]["ranges"], [])
            self.assertEqual(reopened.corrections("other"), {})
            reopened.correct("audio", "Q1", None)
            self.assertEqual(reopened.corrections("audio"), {})

    def test_version_and_content_boundaries(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cache = Cache(root)
            key = recognition_key("abc", "tiny.en")
            task = Task("a", "tiny.en", root / "first", key=key, exam={"old": True})
            task.sentences = [dict(start=1, end=2, text="Question one.")]
            cache.save(task)
            copy = Task("b", "tiny.en", root / "renamed", key=key)
            self.assertTrue(cache.restore(copy))
            self.assertEqual(copy.exam, task.exam)
            with patch("app.exam.VERSION", "next"):
                self.assertTrue(cache.restore(copy))
                self.assertEqual(copy.exam["kind"], "CET-4")
            self.assertNotEqual(key, recognition_key("abc", "base.en"))
            self.assertNotEqual(key, recognition_key("xyz", "tiny.en"))
            cache.clear()
            self.assertFalse(cache.restore(copy))
