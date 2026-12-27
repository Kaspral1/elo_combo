"""Other model backends with the same interface as model.ClaudeSession: Codex and Ollama.

Model keys in the config: "codex:<model>", "ollama:<model>"; anything else is a Claude model.
"""
from __future__ import annotations

import glob
import http.client
import json
import os
import queue
import shutil
import socket
import subprocess
import threading
import time

from . import apikey, limits
from .lang import tr
from .model import ClaudeSession, ModelError, _env, end_process

OLLAMA_HOST = ("127.0.0.1", 11434)
OLLAMA_CTX = 12288
OLLAMA_KEEP = 8  # past messages sent again with each request


def create(key: str, effort: str, system_prompt: str):
    if key.startswith("codex:"):
        return CodexSession(key[6:], effort, system_prompt)
    if key.startswith("ollama:"):
        return OllamaSession(key[7:], effort, system_prompt)
    return ClaudeSession(key, effort, system_prompt)


def discover() -> list[tuple[str, str, str]]:
    """Models usable now: [(key, label, group)]. Slow (seconds): call from a worker thread."""
    out = []
    try:
        out += limits.claude_models()
    except (ModelError, OSError):
        pass
    try:
        s = CodexSession("", "low", "")
        try:
            out += [("codex:" + m, label, "codex") for m, label in s.models()]
        finally:
            s.stop()
    except (ModelError, OSError):
        pass
    try:
        for m in _ollama_get("/api/tags").get("models", []):
            out.append(("ollama:" + m["name"], m["name"].split("/")[-1].removesuffix(":latest"), "ollama"))
    except (OSError, ValueError, http.client.HTTPException):
        pass
    return out


def _says(*cmd: str, env: dict) -> str:
    """What a short command prints; '' when the program is missing or hangs."""
    exe = shutil.which(cmd[0], path=env["PATH"])
    if not exe:
        return ""
    try:
        r = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, timeout=20, env=env, stdin=subprocess.DEVNULL)
        return r.stdout + r.stderr
    except (OSError, subprocess.TimeoutExpired):
        return ""


def status(claude_key: bool) -> dict[str, tuple[bool, str]]:
    """How each provider is connected: {"claude" | "codex" | "ollama": (works, text for the user)}.
    Slow (seconds): call from a worker thread. claude_key: the settings choose the API key."""
    out = {}
    env = _env()
    if not shutil.which("claude", path=env["PATH"]):
        out["claude"] = False, tr("The Claude Code program (claude) is not installed.", "Program Claude Code (claude) nie jest zainstalowany.")
    elif claude_key:
        try:
            saved = bool(apikey.get())
            out["claude"] = saved, tr("Uses your API key, paid for by use.", "Używa Twojego klucza API, płatnego według zużycia.") if saved \
                else tr("No API key is saved yet.", "Nie ma jeszcze zapisanego klucza API.")
        except apikey.KeyStoreError as e:
            out["claude"] = False, str(e)
    else:
        try:
            found = json.loads(_says("claude", "auth", "status", env=env) or "{}")
        except ValueError:
            found = {}
        plan = str(found.get("subscriptionType") or "").capitalize()
        if not found.get("loggedIn"):
            out["claude"] = False, tr("Not signed in. Run claude in a terminal and sign in.", "Brak logowania. Uruchom claude w terminalu i zaloguj się.")
        elif plan:
            out["claude"] = True, tr("Signed in with a Claude account, plan: ", "Zalogowano kontem Claude, abonament: ") + plan
        else:
            out["claude"] = True, tr("Signed in through the claude program.", "Zalogowano przez program claude.")
    codex = _codex_env()
    if not shutil.which("codex", path=codex["PATH"]):
        out["codex"] = False, tr("The Codex program (codex) is not installed.", "Program Codex (codex) nie jest zainstalowany.")
    elif "logged in using" in _says("codex", "login", "status", env=codex).lower():
        out["codex"] = True, tr("Signed in with a ChatGPT account.", "Zalogowano kontem ChatGPT.")
    else:
        out["codex"] = False, tr("Not signed in. Run codex login in a terminal.", "Brak logowania. Uruchom codex login w terminalu.")
    try:
        n = len(_ollama_get("/api/tags").get("models", []))
        out["ollama"] = n > 0, tr("Running on this computer, models: ", "Działa na tym komputerze, modele: ") + str(n) if n \
            else tr("Running, but it has no models yet. Download one with: ollama pull NAME", "Działa, ale nie ma jeszcze modeli. Pobierz któryś poleceniem: ollama pull NAZWA")
    except (OSError, ValueError, http.client.HTTPException):
        out["ollama"] = False, tr("Not running. Install Ollama or start it.", "Nie działa. Zainstaluj Ollamę albo ją uruchom.")
    return out


# ---------------------------------------------------------------- Codex
# Tool features switched off, as in Hyperglide's CodexAppServer: Codex only writes text here.
_OFF = ["shell_tool", "unified_exec", "unified_exec_tty", "shell_snapshot", "apply_patch_freeform", "apps", "plugins",
        "remote_plugin", "browser_use", "browser_use_external", "computer_use", "in_app_browser", "image_generation",
        "view_image", "multi_agent", "goals", "sleep_tool", "tool_suggest", "hooks", "memories", "code_mode_host",
        "js_repl", "realtime_conversation", "skill_mcp_dependency_install", "workspace_dependencies", "worktrees",
        "web_search_request"]
_ITEMS = {"userMessage", "agentMessage", "reasoning", "plan", "contextCompaction"}


def _codex_env() -> dict:
    env = {k: v for k, v in _env().items()
           if (not k.startswith("CODEX_") or k == "CODEX_HOME") and not k.startswith("OPENAI_")
           and "API_KEY" not in k and not k.endswith("_BASE_URL")}
    # codex is a Node script; the login session's PATH has no nvm
    nodes = sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/*/bin")), reverse=True)
    env["PATH"] = ":".join([env["PATH"], *nodes])
    return env


class CodexSession:
    """`codex app-server` (JSON-RPC over stdio) with the ChatGPT sign-in; one throwaway thread per session."""

    def __init__(self, model: str, effort: str, system_prompt: str):
        self.model, self.effort, self.system_prompt = model, effort, system_prompt
        self.proc: subprocess.Popen | None = None
        self.events: queue.Queue = queue.Queue()
        self.on_usage = None
        self._id = 0
        self._thread = ""
        self._early: list[dict] = []

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def stop(self) -> None:
        proc, self.proc, self._thread = self.proc, None, ""
        end_process(proc)

    def _start(self) -> None:
        env = _codex_env()
        exe = shutil.which("codex", path=env["PATH"])
        if not exe:
            raise ModelError(tr("The command `codex` (Codex CLI) was not found.", "Nie znalazłem polecenia `codex` (Codex CLI)."))
        args = [exe, "app-server"]
        for f in _OFF:
            args += ["-c", f"features.{f}=false"]
        for c in ('web_search="disabled"', 'sandbox_mode="read-only"', 'approval_policy="never"',
                  'history.persistence="none"', "check_for_update_on_startup=false", "include_apps_instructions=false",
                  "include_permissions_instructions=false", "include_environment_context=false",
                  "project_doc_max_bytes=0", "project_doc_fallback_filenames=[]", 'model_provider="openai"'):
            args += ["-c", c]
        self.events = queue.Queue()
        self._early = []
        self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     text=True, bufsize=1, env=env, cwd=_empty_dir(), start_new_session=True)
        threading.Thread(target=self._read, args=(self.proc, self.events), daemon=True).start()
        try:
            self._sign_in()
        except BaseException:
            self.stop()  # or the next request would skip these checks
            raise

    def _sign_in(self) -> None:
        self._request("initialize", {"clientInfo": {"name": "elo_combo", "title": "elo_combo", "version": "1"},
                                     "capabilities": {"experimentalApi": True}})
        self._write({"jsonrpc": "2.0", "method": "initialized"})
        account = self._request("account/read", {}).get("account") or {}
        if account.get("type") != "chatgpt":
            raise ModelError(tr("Codex is not signed in with a ChatGPT account. Run `codex login` in a terminal.",
                                "Codex nie jest zalogowany kontem ChatGPT. Uruchom `codex login` w terminalu."))

    @staticmethod
    def _read(proc, q) -> None:
        for line in proc.stdout:
            try:
                q.put(json.loads(line))
            except ValueError:
                continue
        q.put({"_exit": proc.wait()})

    def _write(self, obj: dict) -> None:
        proc = self.proc
        if proc is None:
            raise ModelError(tr("Codex was stopped.", "Codex został zatrzymany."))
        try:
            proc.stdin.write(json.dumps(obj) + "\n")
            proc.stdin.flush()
        except OSError:
            raise ModelError(tr("The codex process ended.", "Proces codex zakończył się."))

    def _next(self, timeout: float) -> dict:
        """The next message. Anything Codex asks permission for is refused."""
        end = time.monotonic() + timeout
        while True:
            try:
                m = self.events.get(timeout=max(0.1, end - time.monotonic()))
            except queue.Empty:
                self.stop()
                raise ModelError(tr("Codex did not answer in time.", "Codex nie odpowiedział na czas."))
            if "_exit" in m:
                self.proc = None
                raise ModelError(tr("The codex process ended (code %s).", "Proces codex zakończył się (kod %s).") % m["_exit"])
            if "id" in m and "method" in m:
                self._write({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "not supported"}})
                continue
            return m

    def _request(self, method: str, params: dict, timeout: float = 30) -> dict:
        self._id += 1
        rid = self._id
        self._write({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        while True:
            m = self._next(timeout)
            if m.get("id") == rid and "method" not in m:
                if "error" in m:
                    raise ModelError("Codex: " + str(m["error"].get("message", ""))[:300])
                return m.get("result") or {}
            if "method" in m:
                self._early.append(m)

    def models(self) -> list[tuple[str, str]]:
        if not self.alive():
            self._start()
        data = self._request("model/list", {"includeHidden": False}).get("data") or []
        return [(m.get("model") or m["id"], m.get("displayName") or m["id"]) for m in data]

    def limits(self) -> dict:
        if not self.alive():
            self._start()
        return self._request("account/rateLimits/read", {})

    def _open_thread(self) -> None:
        cfg = self._request("config/read", {}).get("config")
        if not isinstance(cfg, dict):
            raise ModelError(tr("Codex: its configuration could not be read.", "Codex: nie udało się odczytać konfiguracji."))
        off = lambda k: {name: {"enabled": False} for name in (cfg.get(k) or {})}
        r = self._request("thread/start", {
            "model": self.model, "modelProvider": "openai", "allowProviderModelFallback": False, "cwd": _empty_dir(),
            "ephemeral": True, "approvalPolicy": "never", "sandbox": "read-only", "environments": [], "dynamicTools": [],
            "baseInstructions": self.system_prompt,
            "config": {"mcp_servers": off("mcp_servers"), "plugins": off("plugins"),
                       "features": dict.fromkeys(_OFF, False), "web_search": "disabled"}})
        if r.get("model") != self.model:
            raise ModelError(tr(f"Codex used another model ({r.get('model')}) instead of {self.model}.",
                                f"Codex podstawił inny model ({r.get('model')}) zamiast {self.model}."))
        self._thread = r["thread"]["id"]

    def send(self, text: str, image_jpeg_b64: str | None = None):
        if not self.alive():
            self._start()
        if not self._thread:
            self._open_thread()
        content = [{"type": "text", "text": text, "text_elements": []}]
        if image_jpeg_b64:
            content.insert(0, {"type": "image", "url": "data:image/jpeg;base64," + image_jpeg_b64})
        self._early = []
        self._request("turn/start", {"threadId": self._thread, "input": content, "environments": [],
                                     "approvalPolicy": "never", "effort": self.effort,
                                     "sandboxPolicy": {"type": "readOnly", "networkAccess": False}})
        used, seen, current, error = None, set(), None, None
        try:
            while True:
                m = self._early.pop(0) if self._early else self._next(180)
                method, p = m.get("method", ""), m.get("params") or {}
                if p.get("threadId") not in (None, self._thread):
                    continue
                item = p.get("item") or {}
                if method in ("item/started", "item/completed") and item.get("type") not in _ITEMS or method == "hook/started":
                    self.stop()
                    raise ModelError(tr("Codex tried to use a tool (%s), so it was stopped.",
                                        "Codex próbował użyć narzędzia (%s), więc go zatrzymałem.") % item.get("type", "hook"))
                if method == "item/agentMessage/delta" or \
                        method == "item/completed" and item.get("type") == "agentMessage" and item.get("id") not in seen:
                    mid = p.get("itemId") or item.get("id")
                    if current not in (None, mid):
                        yield "\n"
                    current = mid
                    seen.add(mid)
                    yield p.get("delta") or item.get("text") or ""
                elif method == "thread/tokenUsage/updated":
                    used = (p.get("tokenUsage") or {}).get("last") or used
                elif method == "error" and not p.get("willRetry"):
                    error = p.get("error")
                elif method == "turn/completed":
                    turn = p.get("turn") or {}
                    if turn.get("status") != "completed":
                        raise ModelError("Codex: " + str((turn.get("error") or error or {}).get("message")
                                                         or turn.get("status"))[:300])
                    return
        finally:
            if used and self.on_usage:
                cached = used.get("cachedInputTokens") or 0
                self.on_usage({"input": max(0, (used.get("inputTokens") or 0) - cached), "cache_read": cached,
                               "output": used.get("outputTokens") or 0, "cost_usd": 0, "replies": 1})


def _empty_dir() -> str:
    from .kwin import RUNTIME_DIR
    d = os.path.join(RUNTIME_DIR, "codex")
    os.makedirs(d, exist_ok=True)
    return d


# ---------------------------------------------------------------- Ollama
def _ollama_get(path: str, body: dict | None = None) -> dict:
    c = http.client.HTTPConnection(*OLLAMA_HOST, timeout=5)
    try:
        c.request("POST" if body else "GET", path, json.dumps(body) if body else None)
        return json.loads(c.getresponse().read())
    finally:
        c.close()


class OllamaSession:
    """A model on this computer through the Ollama server. Nothing leaves the machine."""

    def __init__(self, model: str, effort: str, system_prompt: str):
        self.model, self.effort, self.system_prompt = model, effort, system_prompt
        self.on_usage = None
        self.messages: list[dict] = []
        self._conn: http.client.HTTPConnection | None = None
        self._caps: list | None = None

    def stop(self) -> None:
        conn, self._conn = self._conn, None
        self.messages = []
        if conn and conn.sock:
            try:
                conn.sock.shutdown(socket.SHUT_RDWR)  # wakes the reading thread; Ollama stops generating
            except OSError:
                pass

    def send(self, text: str, image_jpeg_b64: str | None = None):
        conn = http.client.HTTPConnection(*OLLAMA_HOST, timeout=300)
        try:
            if self._caps is None:
                self._caps = _ollama_get("/api/show", {"model": self.model}).get("capabilities") or []
            msg = {"role": "user", "content": text}
            if image_jpeg_b64 and "vision" in self._caps:
                msg["images"] = [image_jpeg_b64]
            elif image_jpeg_b64:
                msg["content"] += "\n(You cannot see images: use the element list.)"
            body = {"model": self.model, "stream": True, "keep_alive": "10m",
                    "messages": [{"role": "system", "content": self.system_prompt}, *self.messages[-OLLAMA_KEEP:], msg],
                    "options": {"temperature": 0.2, "num_ctx": OLLAMA_CTX, "num_predict": 800}}
            if "thinking" in self._caps:
                body["think"] = False
            self._conn = conn
            conn.request("POST", "/api/chat", json.dumps(body))
            resp = conn.getresponse()
            if resp.status != 200:
                raise ModelError("Ollama: " + resp.read().decode("utf-8", "replace")[:300])
            reply = ""
            while True:
                line = resp.readline()
                if not line:
                    raise ModelError(tr("Ollama broke off the answer.", "Ollama przerwała odpowiedź."))
                d = json.loads(line)
                if d.get("error"):
                    raise ModelError("Ollama: " + str(d["error"])[:300])
                part = (d.get("message") or {}).get("content") or ""
                reply += part
                if part:
                    yield part
                if d.get("done"):
                    msg.pop("images", None)  # an old screenshot is not worth its tokens
                    self.messages += [msg, {"role": "assistant", "content": reply}]
                    if self.on_usage:
                        self.on_usage({"input": d.get("prompt_eval_count") or 0, "output": d.get("eval_count") or 0,
                                       "cache_read": 0, "cost_usd": 0, "replies": 1})
                    return
        except (OSError, ValueError, http.client.HTTPException) as e:
            raise ModelError(tr(f"Ollama does not respond ({type(e).__name__}). Is the service running?",
                                f"Ollama nie odpowiada ({type(e).__name__}). Czy usługa działa?"))
        finally:
            conn.close()
