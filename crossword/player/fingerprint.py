"""Proof that nothing was edited mid-run: hashes of the code, prompts and settings on disk."""
from __future__ import annotations

import hashlib
from pathlib import Path

PLAYER = Path(__file__).parent
ENGINE = PLAYER.parent


def _hash(files, extra: str = "") -> str:
    digest = hashlib.sha256(extra.encode())
    for path in sorted(files):
        digest.update(path.read_text(encoding="utf-8").encode())
    return digest.hexdigest()[:16]


def fingerprint(model: str) -> str:
    """The player alone: its code, prompts, personas and model."""
    return _hash(PLAYER.glob("*.py"), model)


def engine_fingerprint() -> str:
    """Everything the engine is made of. Only the policy file may differ between rounds."""
    return _hash(ENGINE.rglob("*.py"))
