"""The user's own Anthropic API key, kept in the password store of the desktop (KWallet) through the Secret Service.

It is never written to config.json, the history or a log. The `claude` CLI gets it in its environment.
"""
from __future__ import annotations

import threading

from .lang import tr

NAME = {"service": "elo_combo", "account": "anthropic"}
_lock = threading.Lock()
_known: str | None = None  # None: not read yet
version = 0                # grows with every change of the key, so that a running session is not kept with the old one
in_use = False             # the setting claude_login is "key"


class KeyStoreError(Exception):
    pass


def _secret():
    try:
        import gi
        gi.require_version("Secret", "1")
        from gi.repository import Secret
    except (ImportError, ValueError):
        raise KeyStoreError(tr("The key cannot be stored safely: the package gir1.2-secret-1 is missing.",
                               "Nie można bezpiecznie zapisać klucza: brakuje pakietu gir1.2-secret-1."))
    kind = Secret.SchemaAttributeType.STRING
    return Secret, Secret.Schema.new("io.github.kaspral1.elo_combo", Secret.SchemaFlags.NONE, {k: kind for k in NAME})


def _call(fn):
    try:
        return fn(*_secret())
    except KeyStoreError:
        raise
    except Exception as e:  # GLib.Error: no password store, or the user did not unlock it
        raise KeyStoreError(tr("The password store (KWallet) did not answer: ", "Magazyn haseł (KWallet) nie odpowiedział: ") + str(e)[:150])


def get() -> str:
    """The saved key or ''. May show the window that unlocks the password store."""
    global _known
    with _lock:
        if _known is None:
            _known = _call(lambda s, schema: s.password_lookup_sync(schema, NAME, None)) or ""
        return _known


def save(key: str) -> None:
    """'' removes the saved key."""
    global _known, version
    with _lock:
        if key:
            if not _call(lambda s, schema: s.password_store_sync(schema, NAME, s.COLLECTION_DEFAULT, "elo_combo: Anthropic API key", key, None)):
                raise KeyStoreError(tr("The password store did not accept the key.", "Magazyn haseł nie przyjął klucza."))
        else:
            _call(lambda s, schema: s.password_clear_sync(schema, NAME, None))
        _known = key
        version += 1


def into(env: dict) -> dict:
    """The environment for the claude CLI. With the key chosen, nothing else may sign it in."""
    if in_use:
        key = get()
        if not key:
            raise KeyStoreError(tr("No API key is saved. Add it in the settings, or choose signing in with the Claude account.",
                                   "Nie ma zapisanego klucza API. Dodaj go w ustawieniach albo wybierz logowanie kontem Claude."))
        for k in ("ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN"):
            env.pop(k, None)
        env["ANTHROPIC_API_KEY"] = key
    return env
