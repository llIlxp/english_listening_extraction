from collections.abc import Iterator
from importlib.metadata import version
from pathlib import Path
import os

from .base import ProviderEvent, Segment, Word

MODELS = ("tiny.en", "base.en", "small.en", "medium.en", "tiny", "base", "small", "medium", "large-v3")


class LocalProvider:
    name = "faster-whisper"
    capabilities = {"incremental_segments": True, "segment_timestamps": True, "word_timestamps": True}

    def __init__(self, model: str, cache: Path):
        if model not in MODELS:
            raise ValueError("Unsupported model")
        self.model = model
        self.cache = cache

    def transcribe(self, audio: Path) -> Iterator[ProviderEvent]:
        yield ProviderEvent(kind="status", message="正在加载本地识别引擎…")
        try:
            from faster_whisper import WhisperModel
        except (ImportError, OSError) as exc:
            raise RuntimeError("本地识别引擎无法加载，请按 README 安装依赖；Windows 还需可用的 Visual C++ 运行库。") from exc

        options = dict(device="cpu", compute_type="int8", cpu_threads=min(4, os.cpu_count() or 1),
                       download_root=str(self.cache))
        yield ProviderEvent(kind="status", message="正在读取已下载模型…")
        try:
            model = WhisperModel(self.model, local_files_only=True, **options)
        except Exception:
            yield ProviderEvent(kind="status", message="正在下载或加载模型，首次需要联网；下载时长取决于模型大小与网络。")
            try:
                model = WhisperModel(self.model, **options)
            except Exception as exc:
                raise RuntimeError("模型下载或加载失败。请检查 Hugging Face 网络连接、磁盘空间和模型缓存；可重试或选择较小模型。") from exc

        yield ProviderEvent(kind="status", message="正在识别（CPU / INT8），结果将逐段显示…")
        try:
            segments, _ = model.transcribe(str(audio), language="en", word_timestamps=True, vad_filter=True)
            for item in segments:
                segment = Segment(start=item.start, end=item.end, text=item.text.strip(), words=[
                    Word(start=word.start, end=word.end, text=word.word, confidence=word.probability)
                    for word in (item.words or [])
                ])
                if segment.text:
                    yield ProviderEvent(kind="segment", segment=segment)
        except Exception as exc:
            raise RuntimeError("音频解码或识别失败。请确认文件有效且内存充足，可尝试较小模型或 WAV 文件。") from exc
        yield ProviderEvent(kind="complete", provider_version=version("faster-whisper"))
