# elo_combo

**English** · [Polski](docs/README.pl.md) · [Deutsch](docs/README.de.md) · [Español](docs/README.es.md) ·
[Français](docs/README.fr.md) · [Português (Brasil)](docs/README.pt-BR.md) · [简体中文](docs/README.zh-CN.md) ·
[日本語](docs/README.ja.md)

Tell your Linux desktop what to do, by voice or text, and an AI model does it with your mouse, keyboard and windows.
For KDE Plasma 6 on Wayland. Works with Claude, Codex or a local Ollama model. The interface is in
English and Polish.



https://github.com/user-attachments/assets/0eb356eb-e6ef-43c1-8f76-5b25180f318c



<img src="docs/images/bar-question.png" width="700" alt="The bar during a task: elo_combo asks whether it may use Firefox">

<img src="docs/images/bar-reply.png" width="700" alt="The bar after a task, with the answer">

## How it works

1. **You ask.** Press `Ctrl+Alt+H` and type, or double-tap Ctrl and speak.
2. **It looks.** The app lists the buttons, fields and text of the active window. If the window does not expose them, it
   reads the text from a picture. The model can also ask for a screenshot.
3. **The model answers with short commands**, such as `click #12` or `type "hello"`. They run while the answer is still
   arriving.
4. **It looks again** and goes on until the task is done. You can add to the request, pause it or stop it at any time.

A task can also run in a separate hidden browser while you keep working. Simple requests, such as "new tab", run
without a model.

**Before you use it:**

- The app asks before the model sees or uses a program, and checks this in code. You can allow a program for good.
- The model is told to ask before it sends, buys or deletes something. The code does not enforce this, so watch
  important tasks.
- The contents of the window, and screenshots when used, go to the provider of the model: Anthropic for Claude, OpenAI
  for Codex. With Ollama they stay on your computer.

## Requirements

KDE Plasma 6 on Wayland, `python3-pyqt6`, `python3-gi`, `gir1.2-atspi-2.0`, `python3-evdev`, `ydotool` with `ydotoold`
running and write access to `/dev/uinput`, `spectacle`, `wl-clipboard`, `qdbus6`, `busctl`, and the Claude Code
CLI (`claude`) signed in. Python 3.11 or newer.

Optional:

- `tesseract-ocr`, and `tesseract-ocr-pol` for Polish: windows without controls
- `pw-record` (`pipewire-bin`) and [Handy](https://github.com/cjpais/Handy): dictation
- Brave, Chrome or Chromium: the background browser
- `bubblewrap`: the agent's scripts
- `pdftotext` (`poppler-utils`): reading PDF files
- Piper or `spd-say`: reading replies aloud

## Install

```sh
git clone https://github.com/Kaspral1/elo_combo.git
cd elo_combo
./install.sh
elo_combo          # starts the tray app
elo_combo toggle   # show or hide the bar (bound to Ctrl+Alt+H)
elo_combo history  # open the history of all tasks
elo_combo files    # open the agent's folder
elo_combo notes    # open the notes window
elo_combo settings # permissions and schedule
```

`install.sh` links `~/.local/bin/elo_combo`, adds a menu entry and an autostart entry,
and enables the `ydotool` user service. On first run the app sets the ydotoold virtual mouse
to a flat acceleration profile so relative moves are 1:1.

Settings live in `~/.config/elo_combo/config.json` (`model`, `effort`, `max_steps`, `bar_pos`,
`custom_instructions`, `shortcut`, `language`).

### Language

The app follows the language of the system: Polish on a Polish system, English on any other. Choose one yourself under
**⚙** > **Language**; the change works after you start the app again. The simple phrases below are understood in both
languages at any time. Requests to the model can be in any language it knows. Dictation depends on the languages of your
Handy model.

### Updating from hyperglide-linux

That was the name of this project before. Clone this repository again and run `./install.sh`. It closes the old app, moves
its settings, permissions, history and other data and the agent's folder to the new names, and removes the old command,
menu and autostart entries, shortcuts and capture helper. If a new folder already exists, the old one is left where it is
and the script says so.

## Without a model

These run on the computer and use no tokens. Phrases work typed or dictated. The [Polish README](docs/README.pl.md) lists
the Polish ones.

| Say | What happens |
| --- | --- |
| "new tab", "refresh", "go back" | Browser shortcuts, only when a browser is in front |
| "scroll down", "again" | Scrolls the active window; repeat within 30 s |
| "undo", "copy", "paste" | Ctrl+Z, C, V; left to the model in terminals |
| "open Dolphin", "open wikipedia.org" | Switches to or launches an app with that exact name; opens the page |
| "save note. Text" | Saves a text note |
| "save this", "save this with a note. Description" | Saves a screenshot of the monitor under the pointer |
| "save selection", "save clipboard" | Saves selected or copied text or image (never passwords) |
| "show notes", "copy the last note" | Opens the notes window; copies the newest note |
| "save macro NAME" | Saves the last finished task |
| "NAME" or "run macro NAME" | Replays it |
| "show macros", "delete macro NAME" | Lists macros; moves one to `macros/usuniete` |
| "run macro NAME every day at 8:00" | Schedules it; also "on weekdays", "on Mondays and Wednesdays", "at 8 pm" |
| "stop running macro NAME", "show schedule" | Removes it from the schedule; opens the schedule |
| "revoke full access", "access settings" | Goes back to asking; opens the settings |

Anything else goes to the model. Turn instant actions off with `"instant_commands": false`.

A macro replays its recorded steps and finds buttons again by role and name. Points clicked by
coordinates replay only in a window of the same app and size. If a step cannot run, the model
finishes the task. If the recorded task ended with an answer, the macro does not replay
steps: the model does the task anew each time. Confirmations are
asked on every run. Macros hold the text that was typed, so don't record passwords.

Notes and macros are plain local files in `~/.local/share/elo_combo/`.

## Settings

Open them with the **⚙** button in the bar, "Settings" in the tray menu, "elo_combo settings" said to the bar, or the
command `elo_combo settings`.

<img src="docs/images/settings-general.png" width="600" alt="Settings, the General tab">

The first tab has:

- **Language** of the app.
- **Step limit** for one task: 40, 80 (default), 150, 300 or none. It works at once, also during a task. A task that
  reaches it can be resumed. Waiting does not count. With any limit, a task ends after 5 replies in a row that could not be run.
- **Thinking** (`effort`) and **standing instructions** for the model, both from the next task on.
- **Screenshots** for the model: when needed (default), always or never, and their size: 800, 1120 (default) or 1568 pixels.
  With "never" the model gets only the list of controls and text, so it cannot judge pictures or icons.
- Instant actions, pausing when you use the mouse, and starting with the system.

**Commands** holds your own phrases: a short one stands for a whole request. **Voice and shortcuts** has reading replies aloud,
when the microphone goes off, and the global shortcuts. Permissions
and the schedule have their own tabs. The remaining options are in `config.json`.

**Appearance** has the opacity of the bar's background (the text stays fully visible) and **Keep the bar above all windows**. Turned
off, the bar is an ordinary window: others can cover it and it has its place on the taskbar. It comes forward when the agent asks
something.

Changes wait until you click **Apply**; the window says so and shows when they are saved. **Undo changes** drops them. Only the
schedule is saved at once.

### Reading aloud

Replies are read on this computer, without tokens or the internet. With [Piper](https://github.com/OHF-Voice/piper1-gpl)
the voice sounds natural; without it the system's `spd-say` is used. While a reply is being read, **Silence** on the bar (or
`elo_combo quiet`) silences that reply and the task goes on. **Read replies aloud** in the tray menu turns
reading off for good. elo_combo looks for Piper voices here, `en_*` in the
English app and `pl_*` in the Polish one:

```sh
python3 -m venv ~/.local/share/piper-tts/venv
~/.local/share/piper-tts/venv/bin/pip install piper-tts
mkdir -p ~/.local/share/piper-tts/voices   # en_US-*.onnx and en_US-*.onnx.json from huggingface.co/rhasspy/piper-voices
```

### Dictating in the Claude app

`Ctrl+Alt+M` works in any window: it brings the last used Claude window forward and presses its own dictation key, Ctrl+D.
Press it again to end the dictation. A desktop task waits until you send the message with Enter or leave that window.

## Moving the bar

Drag the bar by **⠿** or by its empty background. Click **⠿** to choose one of six places. The place is remembered (relative
to the screen); the bar opens there on the screen with the pointer. Near the bottom edge it grows upwards. When the agent has
to click under the bar, the bar still jumps to the other edge.

## App permissions

Before the model sees or uses an app, elo_combo asks: not at all, for this task, or always.
This is checked in code before every look and every action, whatever the model writes. Change it in
Settings (tray menu or `elo_combo settings`):

<img src="docs/images/settings-access.png" width="600" alt="Settings, the App access tab">

- **Ask about every app** (default). Apps allowed for good are listed and can be removed.
  Terminals are refused unless you turn on asking about them.
- **Full access**. No questions, terminals included. Also a checkbox in the tray menu. Turning it
  off works at once, also during a task. It can only be turned on with a click.

You can allow apps before a task: the list has the apps the agent has asked about before, then the open ones, then all
installed ones. "Agent's permissions" in the tray menu, or "permissions" said to the bar, opens it.

The agent cannot widen its own permissions. A click on a permission control is ignored when it comes together with the
agent's own input, and permissions written into `config.json` past the settings window are dropped at the next start.
A terminal is the exception: with one, the agent can do whatever you can. KRunner counts as a terminal.

Password and authorization windows (polkit, KWallet, pinentry) and elo_combo's own windows are
blocked in both modes. File pickers and screen sharing prompts share one system window, so
elo_combo asks about it in every task. Instant phrases such as "paste" are your own command and
are not asked about. An app with a built-in terminal (an IDE, for example) counts as a normal app.

## Schedule

Scheduled macros run while elo_combo is running, after a 10 second notice (double Esc cancels).
A run missed by more than 30 minutes is skipped. Desktop macros wait until the screen is unlocked.
A question nobody answers for 5 minutes counts as "no". The schedule is in
`~/.config/elo_combo/schedule.json`.

## Background browser

Say "in the background" before a request, or press **Background** in the bar, and the task runs in a separate hidden
browser (Brave, Chrome or Chromium) while you keep using the computer. A desktop task can run at the
same time. The browser is driven through a private DevTools pipe and has its own profile in
`~/.local/share/elo_combo/browser`, so it is signed in nowhere at first. To sign in, choose
"Task browser: show and sign in" in the tray menu, sign in, and close the window. The agent cannot
type into password fields there, open local files or download. It closes after 10 idle minutes.

## Saving tokens

- **Waiting costs nothing.** `wait change` compares small pictures of the window once a second, without
  the model, until something has changed and is still again. A blinking cursor is ignored. If you work in
  another window meanwhile, elo_combo returns to the task window to look when that time is up.
  A plain `wait` of 0.8 seconds or more also ends early when the window has changed and is still again.
- **You set the pace.** The slider "Check the screen every" in the bar is the longest wait before the model looks
  again: 2 to 120 seconds, 2 by default. It works at once, also during a task, and by voice: "check every 20
  seconds". Short is faster but uses more tokens; long suits slow work such as generating images. If the screen
  changes and settles sooner, the wait ends sooner. "auto" leaves the time to the model. Macros keep their own waits.
- **The model can wait longer on its own.** When it starts something that takes minutes (a video, an export, an
  upload), it uses `wait long 420` with its own estimate, up to an hour, and the slider does not cut it short. It
  still looks sooner if the screen changes and settles. Moving the slider during such a wait takes over at once.
- **You can end a wait.** While the agent waits, the bar shows **Ready now**. Click it (or say "ready") when the result is
  there: the agent looks at the screen at once and goes on.
- **An unchanged screen is not sent twice.** When most of the list is the same as in the last look, the model gets only what
  is new, moved or gone. Every sixth list is sent whole again. The background browser always sends whole lists.
- **Long conversations are shortened.** Above 40,000 tokens the model writes itself short notes, and the
  task goes on in a new conversation with those notes, the list of steps and the current screen. Change the
  threshold with `compact_tokens` in `config.json`.
- **A new request starts clean**, with a short record of the last three tasks. A request that refers to the
  previous one ("now do the same...", "fix that") keeps the conversation for up to 50 minutes.
- **Screenshots are reduced** to 1120 pixels (960 in the background browser). The model can ask for a full one.

## Going back to a task

The state of a task is saved after every step, so closing the app, a crash, a restart or double Esc does not
lose it. The bar then shows "Unfinished task" with **Resume** and **Discard**; "resume" or "continue
the task" does the same. The agent returns to the window or page it was working in, checks what is already done
and goes on. Records of the last three tasks are kept too, so "continue" also works after a task that ended.

The files are in `~/.local/share/elo_combo/tasks` (readable only by you) and are ignored after 3 days.
"New conversation" in the tray menu clears them.

## History

"History" in the tray menu, "show history", **All conversations** in the bar's history or
`elo_combo history` opens every past task: what you asked, the answers, questions and, on request, the
steps. You can search, copy, and move single entries to the trash. "New conversation" does not clear it.

The agent can look there too: it uses `history "words"` when you refer to something from before. Only the matching
parts are sent to the model. The files are in `~/.local/share/elo_combo/history`, readable only by you. They
contain the text the agent typed.

## The agent's folder

The agent keeps files in `elo_combo` in your documents folder (for example `~/Documents/elo_combo`; change it with
`files_dir`). If that folder is a checkout of this project, `elo_combo-files` is used instead.
Open it with "Agent's files" in the tray menu, "show the agent's files" or `elo_combo files`.

The folder names are Polish in both languages of the app.

| Folder | What the agent puts there |
| --- | --- |
| `dla-agenta` (for the agent) | nothing: this one is for your files |
| `dokumenty` (documents) | finished results for you: research, comparisons, longer texts |
| `zadania` (tasks) | working data of longer tasks, one subfolder each |
| `skrypty` (scripts) | scripts it can use again |
| `wiedza` (knowledge) | short lessons about sites and apps |

- **Files from you.** Drop them in `dla-agenta` and say, for example, "I gave you a file, summarize it". The agent gets the list
  of its files with each request (also with one added during a task) and only reads them. It understands text, PDF
  (`pdftotext`), Word, Excel, PowerPoint, OpenDocument and pictures. Copy files there: links are not followed.
- **Fewer tokens.** Data goes to a file in batches instead of staying in the conversation. The agent searches files for
  the lines it needs, and a script can count or sort a long list without the model reading it. In the background
  browser it can save the text of a whole page without reading it. Reading a file does not send the screen again.
- **It learns.** Lessons whose file name matches the request, window or page are given to the model at the start of
  a task, at most 3000 characters. You can edit them, or delete them.
- **Limits.** The agent can only name paths inside this folder and cannot delete anything. Older versions of files it
  replaces are kept in `.wersje`; delete them yourself if they take up space. Contents it reads go to the model.
- **Scripts** (`.py`, `.sh`) run without asking, but in a sandbox (`bubblewrap`): this folder read-only, no network, none
  of your other files, at most 60 seconds. Without `bubblewrap` they do not run.

## Pausing and sharing the mouse

- **Pause** in the bar, `Ctrl+Alt+P`, "pause" or `elo_combo pause` holds the task before its next
  step. **Continue** (or "continue") goes on from the same place: the model process and its conversation stay open.
- **Dictating holds the task too**, from the double Ctrl until your text has been transcribed. The agent gets the text before
  its next step and drops the steps it had planned without it. Esc, or a recording without speech, lets it go on. If the
  microphone went off by itself, the task waits until you press Enter or **Continue**.
- **When you move the mouse, use the touchpad or type**, a desktop task waits until you have left them alone for
  3 seconds (`quiet_s`), then brings its window back and goes on. The tray menu turns this off. The agent's own
  input is told apart because it comes from ydotool's virtual device. Tasks in the background browser do not wait.
- **It goes on thinking meanwhile.** It looks at the task window and plans the next step, so the step is ready when
  you stop. This also works while you use another window, unless the task window is minimized.
- **Pictures of a covered window** need a KWin permission. `install.sh` gives it to a separate copy of the Python
  interpreter, `~/.local/share/elo_combo/bin/elo_combo-capture`. elo_combo uses it only for the window of
  the task and only if you allowed that app, but any program running as you could start that copy too. To turn it
  off, remove the copy: the agent then waits until the task window is in front.
- If the task window looks the same as before, the planned step runs. If you scrolled or changed something, the
  model gets a new look at the screen first, in the same conversation. A step already running is not cut in half.

## If something breaks

Controls are read through AT-SPI in a separate helper process (`a11y.py`). If it crashes or the accessibility bus
is gone, the app keeps running and reads the window with OCR; the next look starts a new helper. A crash of the app
itself writes a stack trace to stderr, and the task can be resumed. To keep a log, start the app with
`elo_combo 2>> ~/.local/state/elo_combo.log`. The log contains parts of your requests and of the screen.

## Stopping a task

Press Esc twice within a second in any window (`"double_esc": false` turns it off), click Stop,
or run `elo_combo stop`. This and double Ctrl read the keyboard through evdev, so the user must be
in the `input` group.

## Models

Besides Claude, the model menu lists Codex models (needs the `codex` CLI signed in with ChatGPT)
and models installed in a local Ollama. Codex runs through `codex app-server` with its tools
switched off; the window's contents and screenshots go to OpenAI. With Ollama nothing leaves the computer.

The menu lists every Claude model your account offers in the `claude` CLI, with older ones in a submenu. Long names are shortened
in the bar; point at the name to see all of it.

## Windows without controls

Firefox lists everything the agent needs without a screenshot: controls, fields, pictures and the text of the visible
part of the page. It is the better browser for desktop tasks; Chromium-based ones are read from a picture.

Chromium-based apps (Brave, Chrome, Electron) expose no controls over AT-SPI unless started with
`--force-renderer-accessibility`. When a window lists fewer than 8 controls, its text is read with
Tesseract, in the language of the app when its data is installed, and offered as clickable elements. This takes about
1 s per look and misses icons and empty fields, for which the model asks for a screenshot.
`"ocr": false` turns it off.

## Token usage

The bar shows tokens used by the current task and today (new input + output, cache reads
separately). Hover it for a per-model breakdown and an estimate at API list prices. Daily totals
are kept in `~/.local/state/elo_combo-usage.json`.

The two rings in the bar show how much of your Claude or Codex plan is used: the outer one for the 5 hour limit, the inner one
for the week. They turn yellow at 75% and red at 90%. Hover them to see when the limits reset, click to refresh. The numbers come from
the `claude` and `codex` CLIs and use no tokens. With an API key or a local model the rings are hidden.

## Contributing

Run `git config core.hooksPath .githooks` once after cloning. Commits that contain keys, passwords, your global git e-mail or
paths to your home folder are then stopped. See `.githooks/check.py` for the details and for adding your own private words.

## Compared with the macOS original

This is a Python rewrite of the idea behind [Hyperglide](https://github.com/Szewowsky/Hyperglide), a macOS app in Swift. It
keeps the action language and the way Claude Code is used. The parts that exist only on macOS were replaced:

| Hyperglide for macOS | elo_combo |
| --- | --- |
| AppKit/SwiftUI command bar | PyQt6 frameless bar, placed and kept on top by a KWin script |
| Accessibility API (read controls) | AT-SPI (`gi.repository.Atspi`) |
| CGEvent clicks and typing | AT-SPI actions first, then `ydotool` (uinput); non-ASCII text via `wl-copy` + paste |
| Window list, focus, pointer position | One-shot KWin scripts that call back over D-Bus |
| ScreenCaptureKit | `spectacle` (active window, no decorations), KWin's ScreenShot2 for a covered window |
| `claude -p --input-format stream-json` | Same flags, commands run while the reply streams |
| Global hotkey | KGlobalAccel over D-Bus, default `Ctrl+Alt+H` |
| Voice (Parakeet, Apple Speech) | Double-tap Ctrl: records the mic with `pw-record`, transcribes with `handy --transcribe-file` (Handy's local model), sends the text. Tap Ctrl once to stop, Esc cancels. The mic goes off by itself after 2 minutes of silence (`dictation_silence_s`) or 10 minutes in all (`dictation_max_s`); the text then waits in the bar for Enter |

Not ported: on-screen drawings (`arrow`, `box`, ... become text), the
model-independent check for Send and Delete buttons, continuous conversation, OpenCode and API key providers.

## License

MIT, see [LICENSE](LICENSE). Based on [Hyperglide](https://github.com/Szewowsky/Hyperglide) for macOS,
which is based on [Glide](https://github.com/kendrekaran/glide). Both are under the MIT license.
