"""从 TaskManager.run 看子进程事件如何变成轮询快照。取消和正常退出共用清理路径。"""
import asyncio
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import sqlite3
import sys
from uuid import UUID

from .cache import Cache, recognition_key

from .exam import corrected_exam, parse_exam
from .transcript import Sentence, split_sentences
from .asr.base import ProviderEvent
from .asr.local import LocalProvider

TERMINAL = {"completed", "failed", "cancelled"}


@dataclass
class Task:
    id: str
    model: str
    path: Path
    digest: str = ""
    correction_error: bool = False
    key: str = ""
    status: str = "uploading"
    message: str = "正在接收本机音频…"
    segments: list[dict] = field(default_factory=list)
    sentences: list[dict] = field(default_factory=list)
    corrections: dict = field(default_factory=dict)
    exam: dict | None = None
    provider_version: str | None = None
    receiving: bool = True
    process: asyncio.subprocess.Process | None = None
    runner: asyncio.Task | None = None

    def snapshot(self):
        return dict(id=self.id, model=self.model, status=self.status, message=self.message + (' 缓存或手动修正读取失败。' if self.correction_error else ''),
                    segments=self.segments, sentences=self.sentences, exam=corrected_exam(self.exam, self.corrections) if self.exam else None, provider="faster-whisper", provider_version=self.provider_version,
                    capabilities=LocalProvider.capabilities)


class TaskManager:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.cache = Cache(self.root)
        self.audio_dir = self.root / "audio"
        self.model_dir = self.root / "models"
        self.tasks: dict[str, Task] = {}

    def prepare(self):
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        # Only our UUID-named temporary audio files, never arbitrary directories.
        for path in self.audio_dir.glob("*.audio"):
            try:
                UUID(path.stem)
            except ValueError:
                continue
            if path.is_file() and path.resolve().parent == self.audio_dir.resolve():
                path.unlink()

    def create(self, task_id: str, model: str) -> Task:
        if task_id in self.tasks or any(t.receiving or t.status not in TERMINAL or (t.runner and not t.runner.done()) for t in self.tasks.values()):
            raise ValueError("已有识别任务运行或正在清理，请先取消并稍后重试。")
        # Keep only the newest result; this is not a listening history.
        self.tasks.clear()
        task = Task(task_id, model, self.audio_dir / f"{task_id}.audio")
        self.tasks[task_id] = task
        return task

    def cleanup(self, task: Task):
        if task.path.resolve().parent != self.audio_dir.resolve():
            raise ValueError("Invalid temporary audio path")
        task.path.unlink(missing_ok=True)

    def start(self, task: Task, refresh=False):
        if task.digest:
            task.key = recognition_key(task.digest, task.model)
            try:
                task.corrections = self.cache.corrections(task.digest)
                if not refresh and self.cache.restore(task):
                    task.status, task.message = "completed", "已读取本机识别缓存。"
                    return
            except (sqlite3.Error, ValueError):
                task.correction_error = True
        task.status = "running"
        task.message = "正在启动本地识别进程…"
        task.runner = asyncio.create_task(self.run(task))

    async def run(self, task: Task):
        completed = False
        try:
            env = {**os.environ, "PYTHONIOENCODING": "utf-8", "HF_HUB_DISABLE_TELEMETRY": "1",
                   "HF_HOME": str(self.model_dir / ".hf")}
            task.process = await asyncio.create_subprocess_exec(
                sys.executable, "-u", "-m", "app.asr.worker", str(task.path), task.model, str(self.model_dir),
                cwd=Path(__file__).resolve().parents[1], env=env,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                limit=1024 * 1024,
            )
            # 创建进程也会让出控制权，此时 cancel 可能还拿不到进程句柄。
            if task.status == "cancelled":
                task.process.kill()
            assert task.process.stdout
            async for line in task.process.stdout:
                if task.status == "cancelled":
                    continue
                data = json.loads(line)
                if data.get("kind") == "error":
                    task.status, task.message = "failed", data["message"]
                    continue
                event = ProviderEvent.model_validate(data)
                if event.kind == "status":
                    task.message = event.message
                elif event.kind == "segment" and event.segment:
                    task.segments.append(event.segment.model_dump())
                    task.sentences.extend(s.model_dump() for s in split_sentences(event.segment))
                    task.message = f"已识别至 {event.segment.end:.1f} 秒（音频位置，非完成百分比）"
                elif event.kind == "complete":
                    completed = True
                    task.provider_version = event.provider_version
            code = await task.process.wait()
            if task.status not in TERMINAL:
                task.status = "completed" if code == 0 and completed else "failed"
                if task.status == "completed":
                    task.exam = parse_exam([Sentence.model_validate(row) for row in task.sentences])
                task.message = ("识别完成。" if task.segments else "识别完成，未检测到可识别的英语语音。") if task.status == "completed" else "识别进程意外退出，请检查依赖、内存或重试。"
                if task.key and task.status == "completed" and task.segments:
                    try:
                        self.cache.save(task)
                    except sqlite3.Error:
                        task.message += " 本次结果未能写入缓存。"
        except Exception:
            if task.status != "cancelled":
                task.status, task.message = "failed", "无法启动或读取识别进程，请检查本地依赖并重试。"
        finally:
            if task.process and task.process.returncode is None:
                task.process.kill()
                await task.process.wait()
            self.cleanup(task)

    async def cancel(self, task: Task):
        if (task.runner and not task.runner.done()) or task.status not in TERMINAL:
            task.status, task.message = "cancelled", "识别已取消，基础播放不受影响。"
            if task.process and task.process.returncode is None:
                task.process.kill()
            if task.runner:
                await task.runner
        if not task.receiving:
            self.cleanup(task)

    async def close(self):
        for task in list(self.tasks.values()):
            await self.cancel(task)
