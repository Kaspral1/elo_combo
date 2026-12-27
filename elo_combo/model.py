"""Model backend: a long-lived `claude -p --input-format stream-json` process (Claude Code CLI).

Same flags as Hyperglide's ClaudeStream: no tools, no MCP, no CLAUDE.md, our own system
prompt, token streaming so commands can run while the model is still writing.
"""
from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import threading

from .lang import tr
from . import apikey, usage


def _env() -> dict:
    env = {k: v for k, v in os.environ.items()
           if not (k.startswith("CLAUDE_CODE_") and not k.startswith(("CLAUDE_CODE_USE_", "CLAUDE_CODE_OAUTH_TOKEN")))
           and k not in ("CLAUDECODE", "CLAUDE_PID", "CLAUDE_EFFORT") and not k.startswith("CLAUDE_AGENT_SDK")}
    home = os.path.expanduser("~")
    env["PATH"] = f"{home}/.local/bin:{home}/.claude/local:" + env.get("PATH", "/usr/bin:/bin")
    return env


class ModelError(Exception):
    pass


def claude_env() -> dict:
    """_env with the user's API key, when the settings say so. The other backends never get the key."""
    try:
        return apikey.into(_env())
    except apikey.KeyStoreError as e:
        raise ModelError(str(e))


def end_process(proc) -> None:
    """Ends it without making the caller wait: that may be the window or the keyboard listener."""
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()

    def reap():
        try:
            proc.wait(2)
        except subprocess.TimeoutExpired:
            proc.kill()
    threading.Thread(target=reap, daemon=True).start()


class ClaudeSession:
    def __init__(self, model: str, effort: str, system_prompt: str):
        self.model, self.effort, self.system_prompt = model, effort, system_prompt
        self.proc: subprocess.Popen | None = None
        self.events: queue.Queue = queue.Queue()
        self._stderr: list[str] = []
        self.on_usage = None  # callback(dict) after every reply
        self._cost = 0.0      # the CLI reports a running total per process

    def _start(self) -> None:
        exe = shutil.which("claude", path=_env()["PATH"])
        if not exe:
            raise ModelError(tr("The command `claude` (Claude Code CLI) was not found.", "Nie znalazłem polecenia `claude` (Claude Code CLI)."))
        args = [exe, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
                "--include-partial-messages", "--model", self.model, "--effort", self.effort, "--tools", "",
                "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--safe-mode",
                "--disable-slash-commands", "--no-session-persistence", "--system-prompt", self.system_prompt]
        self.events = queue.Queue()
        self._stderr = []
        self._cost = 0.0
        self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, bufsize=1, env=claude_env(), cwd=os.path.expanduser("~"),
                                     start_new_session=True)
        threading.Thread(target=self._read, args=(self.proc, self.events), daemon=True).start()
        threading.Thread(target=self._read_err, args=(self.proc,), daemon=True).start()

    def _read(self, proc, q) -> None:
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                q.put(json.loads(line))
            except json.JSONDecodeError:
                continue
        q.put({"type": "_exit", "code": proc.wait()})

    def _read_err(self, proc) -> None:
        for line in proc.stderr:
            self._stderr.append(line.rstrip())
            del self._stderr[:-20]

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def stop(self) -> None:
        proc, self.proc = self.proc, None  # may be called from two threads at once
        end_process(proc)

    def _report(self, u: dict | None, total_cost: float | None = None) -> None:
        if not u:
            return
        cost = 0.0
        if total_cost is not None:
            cost, self._cost = max(0.0, total_cost - self._cost), total_cost
        if self.on_usage:
            self.on_usage(usage.from_cli(u, cost))

    def send(self, text: str, image_jpeg_b64: str | None = None):
        """Send a user turn. Yields text deltas, then returns at the end of the reply."""
        self._partial = None
        try:
            yield from self._send(text, image_jpeg_b64)
        finally:
            # stopped or failed before the final totals: count what the API reported at the start
            self._report(self._partial)

    def _send(self, text: str, image_jpeg_b64: str | None):
        if not self.alive():
            self._start()
        content = []
        if image_jpeg_b64:
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                        "data": image_jpeg_b64}})
        content.append({"type": "text", "text": text})
        msg = {"type": "user", "message": {"role": "user", "content": content}}
        proc = self.proc
        if proc is None:
            raise ModelError(tr("The model was stopped.", "Model został zatrzymany."))
        try:
            proc.stdin.write(json.dumps(msg) + "\n")
            proc.stdin.flush()
        except (OSError, ValueError):
            self.stop()
            raise ModelError(tr("The claude process ended. ", "Proces claude zakończył się. ") + " ".join(self._stderr[-3:]))
        streamed = False
        while True:
            try:
                ev = self.events.get(timeout=180)
            except queue.Empty:
                self.stop()
                raise ModelError(tr("The model did not answer within 3 minutes.", "Model nie odpowiedział w ciągu 3 minut."))
            t = ev.get("type")
            if t == "_exit":
                self.proc = None
                raise ModelError(tr("The claude process ended (code %s). %s", "Proces claude zakończył się (kod %s). %s") % (ev.get("code"), " ".join(self._stderr[-3:])))
            if t == "stream_event":
                e = ev.get("event", {})
                if e.get("type") == "message_start":
                    self._partial = e.get("message", {}).get("usage")
                if e.get("type") == "content_block_delta" and e.get("delta", {}).get("type") == "text_delta":
                    streamed = True
                    yield e["delta"]["text"]
            elif t == "assistant" and not streamed:
                for block in ev.get("message", {}).get("content", []):
                    if block.get("type") == "text":
                        yield block.get("text", "")
            elif t == "result":
                self._partial = None
                self._report(ev.get("usage"), ev.get("total_cost_usd"))
                if ev.get("is_error"):
                    raise ModelError(str(ev.get("result") or ev.get("subtype") or tr("model error", "błąd modelu")))
                return
