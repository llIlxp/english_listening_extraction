import asyncio
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from pydantic import ValidationError

from app.asr.base import Segment, Word
from app.tasks import TaskManager
from app import main
from fastapi import HTTPException


class ResultTests(unittest.TestCase):
    def test_invalid_timestamps_and_confidence_are_rejected(self):
        for start, end in [(-1, 1), (2, 1), (0, float("inf")), (float("nan"), 1)]:
            with self.assertRaises(ValidationError):
                Segment(start=start, end=end, text="invalid")
        with self.assertRaises(ValidationError):
            Word(start=0, end=1, text="word", confidence=1.1)


class FakeProcess:
    def __init__(self):
        self.stdout = asyncio.StreamReader()
        self.returncode = None
        self.exited = asyncio.Event()

    def emit(self, data):
        self.stdout.feed_data((json.dumps(data) + "\n").encode())

    def finish(self, code=0):
        self.returncode = code
        self.stdout.feed_eof()
        self.exited.set()

    def kill(self):
        self.finish(-1)

    async def wait(self):
        await self.exited.wait()
        return self.returncode


class TaskTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.manager = TaskManager(Path(self.directory.name))
        self.manager.prepare()

    async def asyncTearDown(self):
        await self.manager.close()
        self.directory.cleanup()

    def task(self):
        task = self.manager.create(str(uuid4()), "tiny.en")
        task.path.write_bytes(b"temporary audio")
        task.receiving = False
        return task

    async def test_incremental_results_and_completion_cleanup(self):
        process = FakeProcess()
        task = self.task()
        async def spawn(*args, **kwargs):
            return process
        with patch("app.tasks.asyncio.create_subprocess_exec", spawn):
            self.manager.start(task)
            process.emit({"kind": "segment", "segment": {"start": 0, "end": 1, "text": "Hello"}})
            await asyncio.sleep(.01)
            self.assertEqual(task.segments[0]["text"], "Hello")
            self.assertEqual(task.status, "running")
            process.emit({"kind": "complete", "provider_version": "test"})
            process.finish()
            await task.runner
        self.assertEqual(task.status, "completed")
        self.assertFalse(task.path.exists())

    async def test_cancel_during_spawn_blocks_new_task_and_discards_old_result(self):
        process = FakeProcess()
        release = asyncio.Event()
        task = self.task()
        async def spawn(*args, **kwargs):
            await release.wait()
            return process
        with patch("app.tasks.asyncio.create_subprocess_exec", spawn):
            self.manager.start(task)
            cancellation = asyncio.create_task(self.manager.cancel(task))
            await asyncio.sleep(.01)
            with self.assertRaises(ValueError):
                self.manager.create(str(uuid4()), "tiny.en")
            process.emit({"kind": "segment", "segment": {"start": 0, "end": 1, "text": "stale"}})
            release.set()
            await cancellation
        self.assertEqual(task.status, "cancelled")
        self.assertEqual(task.segments, [])
        self.assertFalse(task.path.exists())
        replacement = self.task()
        self.assertNotEqual(replacement.id, task.id)
        await self.manager.cancel(replacement)

    async def test_abnormal_exit_cleans_temporary_audio(self):
        process = FakeProcess()
        task = self.task()
        async def spawn(*args, **kwargs):
            return process
        with patch("app.tasks.asyncio.create_subprocess_exec", spawn):
            self.manager.start(task)
            process.finish(1)
            await task.runner
        self.assertEqual(task.status, "failed")
        self.assertFalse(task.path.exists())

    async def test_startup_only_cleans_owned_audio_files(self):
        owned = self.manager.audio_dir / f"{uuid4()}.audio"
        other = self.manager.audio_dir / "keep.audio"
        owned.write_bytes(b"old")
        other.write_bytes(b"not owned")
        self.manager.prepare()
        self.assertFalse(owned.exists())
        self.assertTrue(other.exists())

    async def test_interrupted_upload_releases_slot_and_file(self):
        class Request:
            async def stream(self):
                yield b"partial audio"
                raise asyncio.CancelledError()
        with patch("app.main.manager", self.manager):
            with self.assertRaises(asyncio.CancelledError):
                await main.transcribe(uuid4(), Request(), "tiny.en")
        task = next(iter(self.manager.tasks.values()))
        self.assertEqual(task.status, "cancelled")
        self.assertFalse(task.receiving)
        self.assertFalse(task.path.exists())
        replacement = self.task()
        await self.manager.cancel(replacement)

    async def test_oversized_upload_releases_slot_and_file(self):
        class Request:
            async def stream(self):
                yield b"too large"
        with patch("app.main.manager", self.manager), patch("app.main.MAX_AUDIO_BYTES", 2):
            with self.assertRaises(HTTPException) as context:
                await main.transcribe(uuid4(), Request(), "tiny.en")
        self.assertEqual(context.exception.status_code, 413)
        task = next(iter(self.manager.tasks.values()))
        self.assertEqual(task.status, "failed")
        self.assertFalse(task.path.exists())


if __name__ == "__main__":
    unittest.main()
