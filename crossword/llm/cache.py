"""Remembers every answer, so an interrupted run resumes without repeating any call.

`salt` separates calls that must be independent even when their text is identical,
such as two runs of the same day.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .base import LLM, T


class CachedLLM:
    def __init__(self, inner: LLM, folder: Path):
        self.inner, self.folder, self.name = inner, folder, inner.name

    def ask(self, system: str, prompt: str, schema: type[T], model: str, salt: str = "") -> T:
        parts = [self.name, model, system, prompt, schema.model_json_schema(), salt]
        key = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()
        path = self.folder / f"{key}.json"
        if path.exists():
            return schema.model_validate_json(path.read_text(encoding="utf-8"))
        answer = self.inner.ask(system, prompt, schema, model, salt)
        self.folder.mkdir(parents=True, exist_ok=True)
        path.write_text(answer.model_dump_json(indent=1), encoding="utf-8")
        return answer
