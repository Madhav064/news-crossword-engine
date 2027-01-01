"""Claude through the Claude Code command line, using the user's own subscription login.

Each call is sealed off: no tools, no project files, no memory, no saved session, and an
empty working folder. The model sees the prompt we pass plus Claude Code's small fixed header.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from pydantic import ValidationError

from .base import LLMError, T, UsageLimit

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def find_claude() -> str:
    found = shutil.which("claude")
    if not found:
        raise LLMError("Claude Code is not installed. Run: npm install -g @anthropic-ai/claude-code")
    # npm's .cmd launcher passes arguments through cmd.exe, which mangles JSON. Use the program itself.
    exe = Path(found).parent / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
    return str(exe) if os.name == "nt" and exe.exists() else found


class ClaudeCode:
    name = "claude-code"

    def __init__(self, timeout: int = 240, tries: int = 3):
        self.timeout, self.tries = timeout, tries
        self.program = find_claude()
        # Leftover variables from a parent Claude session would redirect the login or change behaviour.
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("ANTHROPIC", "CLAUDE"))}

    def ask(self, system: str, prompt: str, schema: type[T], model: str, salt: str = "") -> T:
        problem = ""
        for attempt in range(self.tries):
            if attempt:
                time.sleep(5 * attempt)
            try:
                return schema.model_validate(self._call(system, prompt, schema, model))
            except UsageLimit:
                raise
            except (LLMError, ValidationError, subprocess.TimeoutExpired) as e:
                problem = str(e)[:500]
        raise LLMError(f"{model} failed {self.tries} times: {problem}")

    def _call(self, system, prompt, schema, model) -> dict:
        with tempfile.TemporaryDirectory(prefix="cw-") as tmp:
            system_file = Path(tmp) / "system.txt"
            system_file.write_text(system, encoding="utf-8")
            work = Path(tmp) / "empty"
            work.mkdir()
            done = subprocess.run(
                [self.program, "-p", "--model", model, "--system-prompt-file", str(system_file),
                 "--tools", "", "--safe-mode", "--strict-mcp-config", "--disable-slash-commands",
                 "--no-session-persistence", "--output-format", "json",
                 "--json-schema", json.dumps(schema.model_json_schema())],
                input=prompt, capture_output=True, text=True, encoding="utf-8",
                cwd=work, env=self.env, timeout=self.timeout)
        try:
            reply = json.loads(done.stdout)
        except ValueError:
            raise LLMError((done.stderr or done.stdout or "no output")[-500:]) from None
        if reply.get("is_error") or not reply.get("structured_output"):
            message = str(reply.get("result"))
            if re.search(r"(usage|session|weekly|hour|hit your).{0,20}limit", message, re.I):
                raise UsageLimit(message)
            raise LLMError(message)
        output = reply["structured_output"]
        if EMAIL.search(json.dumps(output)):   # Claude Code shows the model the account email
            raise LLMError("the reply contained an email address, so it was discarded")
        return output
