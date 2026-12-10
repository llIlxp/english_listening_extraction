"""Loopback HTTP service; playback remains independent of ASR."""
from contextlib import asynccontextmanager
import asyncio
from pathlib import Path
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .asr.local import MODELS
from .tasks import TaskManager

manager = TaskManager(Path(__file__).resolve().parents[2] / ".local" / "asr")
MAX_AUDIO_BYTES = 300 * 1024 * 1024


@asynccontextmanager
async def lifespan(app: FastAPI):
    manager.prepare()
    try:
        yield
    finally:
        await manager.close()


app = FastAPI(title="English Listening", version="0.1.0", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.middleware("http")
async def check_origin(request: Request, call_next):
    # Local media upload is not a cross-origin browser API.
    origin = request.headers.get("origin")
    if origin and origin not in {"http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:8000", "http://localhost:8000"}:
        from starlette.responses import JSONResponse
        return JSONResponse({"detail": "不允许跨站访问本地识别服务。"}, status_code=403)
    return await call_next(request)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/asr/models")
def models():
    return {"models": MODELS, "default": "small.en"}


@app.post("/api/asr/tasks/{task_id}")
async def transcribe(task_id: UUID, request: Request, model: str = "small.en"):
    if model not in MODELS:
        raise HTTPException(422, "不支持的模型。")
    try:
        task = manager.create(str(task_id), model)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    try:
        size = 0
        with task.path.open("wb") as output:
            async for chunk in request.stream():
                if task.status == "cancelled":
                    break
                size += len(chunk)
                if size > MAX_AUDIO_BYTES:
                    raise HTTPException(413, "音频超过当前 300 MB 处理上限。")
                output.write(chunk)
        if task.status != "cancelled":
            if not size:
                raise HTTPException(400, "音频文件为空。")
            manager.start(task)
        return task.snapshot()
    except asyncio.CancelledError:
        task.status, task.message = "cancelled", "音频传输已中断。"
        raise
    except Exception as exc:
        task.status, task.message = "failed", "音频传输失败，请重新识别。"
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(400, task.message) from exc
    finally:
        task.receiving = False
        if task.status != "running":
            manager.cleanup(task)


def find_task(task_id: UUID):
    task = manager.tasks.get(str(task_id))
    if not task:
        raise HTTPException(404, "任务不存在或本地服务已重启，请重新识别。")
    return task


@app.get("/api/asr/tasks/{task_id}")
async def task_status(task_id: UUID):
    return find_task(task_id).snapshot()


@app.delete("/api/asr/tasks/{task_id}")
async def cancel_task(task_id: UUID):
    task = find_task(task_id)
    await manager.cancel(task)
    return task.snapshot()
