from collections.abc import Iterator
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TimeRange(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    start: float = Field(ge=0)
    end: float = Field(ge=0)

    @model_validator(mode="after")
    def ordered(self):
        if self.end < self.start:
            raise ValueError("End precedes start")
        return self


class Word(TimeRange):
    text: str
    confidence: float | None = Field(default=None, ge=0, le=1)


class Segment(TimeRange):
    text: str
    words: list[Word] = Field(default_factory=list)


class ProviderEvent(BaseModel):
    kind: Literal["status", "segment", "complete"]
    message: str = ""
    segment: Segment | None = None
    provider_version: str | None = None


class ASRProvider(Protocol):
    name: str
    capabilities: dict[str, bool]

    def transcribe(self, audio: Path) -> Iterator[ProviderEvent]: ...
