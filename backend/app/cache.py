"""本机 SQLite 缓存。restore 先匹配音频和识别配置，再独立检查解析器版本。"""
from contextlib import closing
from importlib.metadata import version
import json
import sqlite3

from . import exam
from .transcript import Sentence


def recognition_key(digest, model):
    return json.dumps([digest, "faster-whisper", version("faster-whisper"), model,
                       "en", "cpu-int8", "vad", "word-timestamps", "sentences-v1"])


class Cache:
    def __init__(self, root):
        self.path = root / "results.sqlite3"

    def connect(self):
        db = sqlite3.connect(self.path, timeout=1)
        db.executescript("""
            CREATE TABLE IF NOT EXISTS corrections (digest TEXT, label TEXT, start REAL NOT NULL,
                                                    PRIMARY KEY(digest, label));
            CREATE TABLE IF NOT EXISTS transcripts (id TEXT PRIMARY KEY, data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS exams (id TEXT, version TEXT, data TEXT NOT NULL,
                                              PRIMARY KEY(id, version));
        """)
        return db

    def restore(self, task):
        with closing(self.connect()) as db, db:
            record = db.execute("SELECT data FROM transcripts WHERE id=?", (task.key,)).fetchone()
            if not record:
                return False
            segments, sentences, provider_version = json.loads(record[0])
            index = db.execute("SELECT data FROM exams WHERE id=? AND version=?",
                               (task.key, exam.VERSION)).fetchone()
            if index:
                parsed = json.loads(index[0])
            else:
                parsed = exam.parse_exam([Sentence.model_validate(row) for row in sentences])
                db.execute("INSERT INTO exams VALUES (?, ?, ?)", (task.key, exam.VERSION, json.dumps(parsed)))
            task.segments, task.sentences = segments, sentences
            task.provider_version, task.exam = provider_version, parsed
            return True

    def save(self, task):
        with closing(self.connect()) as db, db:
            payload = json.dumps([task.segments, task.sentences, task.provider_version])
            db.execute("INSERT OR REPLACE INTO transcripts VALUES (?, ?)", (task.key, payload))
            # 强制重识别后，所有旧解析版本指向的句子都可能已经改变。
            db.execute("DELETE FROM exams WHERE id=?", (task.key,))
            db.execute("INSERT INTO exams VALUES (?, ?, ?)", (task.key, exam.VERSION, json.dumps(task.exam)))

    def corrections(self, digest):
        with closing(self.connect()) as db:
            return dict(db.execute("SELECT label, start FROM corrections WHERE digest=?", (digest,)))

    def correct(self, digest, label, start):
        # 只依赖音频内容与四级入口，切换模型、清空自动缓存或更新解析器都不能丢失修正。
        with closing(self.connect()) as db, db:
            if start is None:
                db.execute("DELETE FROM corrections WHERE digest=? AND label=?", (digest, label))
            else:
                db.execute("INSERT OR REPLACE INTO corrections VALUES (?, ?, ?)", (digest, label, start))

    def clear(self):
        with closing(self.connect()) as db:
            with db:
                db.execute("DELETE FROM exams")
                db.execute("DELETE FROM transcripts")
            db.execute("VACUUM")
