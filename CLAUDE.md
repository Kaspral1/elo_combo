# elo_combo

Formerly Hyperglide for Linux. Hyperglide now means only the macOS original this is based on.

Python/PyQt6 tray app and command bar for KDE Plasma 6 on Wayland. An AI model operates the desktop, or a hidden
browser, by writing short commands that run while its reply streams in. `README.md` describes every feature.

## Commands

```sh
./install.sh                              # link the launcher, menu and autostart entries, capture helper
bin/elo_combo                             # start the tray app (one instance; later calls talk to it over D-Bus)
elo_combo toggle|voice|quiet|pause|stop|quit
python3 -m compileall -q elo_combo         # syntax check
```

There is no build step, manifest or test suite. Dependencies are system packages, see "Requirements" in the README.
A running app keeps the old code until it is restarted.

## Layout

- `elo_combo/app.py`: tray, shortcuts, dictation, routing of requests; `ui.py`: the bar
- `agent.py`: observe, ask, act loop (`Agent` for the desktop, `WebAgent` for the background browser)
- `prompt.py`, `parser.py`: the action language given to the model and its parser
- `perception.py`, `a11y.py`, `ocr.py`, `capture.py`: reading the screen
- `actuation.py`, `kwin.py`, `browser.py`: input, window control, DevTools
- `model.py`, `providers.py`: Claude CLI, Codex, Ollama; `apikey.py`: the API key in KWallet; `limits.py`: plan limits and the list of Claude models
- `lang.py`: the language of the app, `tr()`
- `access.py`: app permissions, checked in code before every look and action
- `phrases.py`, `macros.py`, `schedule.py`: what runs without the model
- `settings.py`, `desktop.py`, `speech.py`: settings window, global shortcuts and autostart, reading aloud
- `tasks.py`, `history.py`, `workspace.py`, `notes.py`: local data
- `bin/`: launcher; `session-logs/`: private notes, never commit

## Conventions and pitfalls

- Every text shown to the user is written as `tr("English", "Polski")` from `lang.py`. The language is read once at the start.
- New spoken phrases in `phrases.py` and `schedule.py` need a Polish and an English form.
- Code, comments and commits are English; commits use `feat:`, `docs:` etc.
- `README.md` is the original. After changing it, change `docs/README.*.md` too. Screenshots in `docs/images/` are English
  and show made-up data only.
- The settings window keeps changes in `draft` until Apply. A new option goes through `_pref`/`_put` and reads with `_get`.
- Agents run in worker threads. Reach the UI only through Qt signals.
- Long waits in the agent must call `_check()`, or pause and stop will not work there.
- Real input comes from ydotool: before testing on the desktop, check that no task is running.
- Dictation records with `pw-record`, not `parecord`, and does not paste through Handy.
- Config is in `~/.config/elo_combo/config.json`, data in `~/.local/share/elo_combo/`.
- After cloning, run `git config core.hooksPath .githooks`: commits with keys, passwords or private data are then stopped.
  Never use `--no-verify` without asking the user.
