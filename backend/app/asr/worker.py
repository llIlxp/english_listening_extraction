"""One disposable CPU worker per task; stdout carries only normalized JSONL."""
import json
from pathlib import Path
import sys

from .local import LocalProvider
from .base import ASRProvider


def main():
    try:
        provider: ASRProvider = LocalProvider(sys.argv[2], Path(sys.argv[3]))
        for event in provider.transcribe(Path(sys.argv[1])):
            print(event.model_dump_json(), flush=True)
    except Exception as exc:
        # Known provider messages are safe; do not expose stack traces or paths.
        message = str(exc) if isinstance(exc, RuntimeError) else "识别进程失败，请检查本地依赖和可用内存。"
        print(json.dumps({"kind": "error", "message": message}, ensure_ascii=True), flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
