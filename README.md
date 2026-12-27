<p align="center"><img src="docs/images/banner.png" alt="elo_combo. Don't click. Just say it."></p>

# elo_combo

**Don't click. Just say it. Your computer does what you say.**

Double-tap Ctrl and speak, or type. An AI agent does the task on your real Linux desktop, with your own mouse, keyboard and
windows.

For **KDE Plasma 6 on Wayland**. Works with Claude, Codex or a local Ollama model. Free, MIT license.

**English** · [Polski](docs/README.pl.md) · [Deutsch](docs/README.de.md) · [Español](docs/README.es.md) ·
[Français](docs/README.fr.md) · [Português (Brasil)](docs/README.pt-BR.md) · [简体中文](docs/README.zh-CN.md) ·
[日本語](docs/README.ja.md)

https://github.com/user-attachments/assets/0eb356eb-e6ef-43c1-8f76-5b25180f318c

## What it does

- **Works in the apps you already have.** It reads the buttons, fields and text of the active window, then clicks and types.
- **Asks first.** Before the model sees or controls an app, you choose: not at all, for this task, or always.
- **Shares the computer with you.** Move the mouse and it waits. Or send the task to a separate hidden browser and keep working.
- **Stops when you say so.** Press Esc twice in any window.
- **Remembers how.** Save a finished task as a macro, replay it by name or run it on a schedule.
- **Easy on tokens.** It usually sends the model a short list of buttons and text, not a screenshot. A screenshot goes only when the model asks for one, and you can turn that off. Waiting costs nothing.
- **Skips the model when it can.** "New tab", "undo" or "open Dolphin" run on your computer and use no tokens.

<img src="docs/images/bar-question.png" width="700" alt="The bar during a task: elo_combo asks whether it may use Firefox">

<img src="docs/images/bar-reply.png" width="700" alt="The bar after a task, with the answer">

## Before you use it

An AI with your mouse and keyboard can make mistakes. Know this first:

- **What leaves your computer.** The contents of the window, and screenshots when used, go to the provider of the model: Anthropic
  for Claude, OpenAI for Codex. With a local Ollama model they stay on your computer.
- **What the code enforces.** App permissions are checked before every look and every action, whatever the model writes.
  Password and authorization windows (polkit, KWallet, pinentry) are always blocked. Terminals are refused unless you allow them.
  Opening an app by its name does not ask.
- **What it does not enforce.** The model is told to ask before it sends, buys or deletes something, but that is only an
  instruction. Watch important tasks.
- **Keyboard access.** Double Ctrl and double Esc need your user in the `input` group. Any program you run can then read the
  keyboard too. Without the group, use `Ctrl+Alt+H` and the Stop button.

More in [App permissions](docs/GUIDE.md#app-permissions).

## Install

You need a Plasma 6 session on Wayland. elo_combo does not work in Cinnamon, GNOME or on X11.

Developed and used on Linux Mint 27 with Plasma 6.6 installed in place of its default desktop. Other distributions are untested, and
package names differ. If you try one, please [open an issue](https://github.com/Kaspral1/elo_combo/issues) and say how it went.

1. Install the packages (names for Ubuntu 26.04 and Mint 27). `ydotool` must be version 1.0 or newer:

   ```sh
   sudo apt install git python3-pyqt6 python3-gi gir1.2-atspi-2.0 python3-evdev ydotool kde-spectacle wl-clipboard qdbus-qt6 libgtk-3-bin
   ```

2. Set up one of these. elo_combo finds it by itself:

   - **Claude**: install the [Claude Code CLI](https://code.claude.com/docs/en/setup) and run `claude` once to sign in, or use your
     own API key
   - **Codex**: install the [Codex CLI](https://developers.openai.com/codex/cli) and run `codex login`
   - **Ollama**: install [Ollama](https://ollama.com/download) and download a model. It is free and runs on your computer

3. Allow the virtual mouse and the double Ctrl, then log out and in again:

   ```sh
   sudo usermod -aG input "$USER"
   ```

4. Get elo_combo and start it:

   ```sh
   git clone https://github.com/Kaspral1/elo_combo.git
   cd elo_combo
   ./install.sh
   elo_combo
   ```

If the shell does not find `elo_combo`, open a new terminal or log out and in again.

Open **⚙** > **Models** to see what is connected and choose the model.

<img src="docs/images/settings-models.png" width="600" alt="Settings, the Models tab: Claude, Codex and Ollama with their state">

Now press `Ctrl+Alt+H` and type something, for example "open Dolphin".

`install.sh` changes only your user account: it links `~/.local/bin/elo_combo`, adds menu and autostart entries, enables the
`ydotool` user service and makes a copy of the Python interpreter that KWin lets take pictures of single windows. It lists
missing programs. Keep the cloned folder: the app runs from it.

### Optional extras

| For | Install |
| --- | --- |
| Your own Anthropic API key, kept in KWallet | `gir1.2-secret-1` |
| Voice | [Handy](https://github.com/cjpais/Handy) with a speech model, and `pipewire-bin` |
| Windows that expose no buttons or text | `tesseract-ocr` (and `tesseract-ocr-pol` for Polish) |
| Tasks in the background | Brave, Chrome or Chromium |
| Scripts written by the agent, run in a sandbox | `bubblewrap` |
| Reading PDF files | `poppler-utils` |
| Replies read aloud | [Piper](docs/GUIDE.md#reading-aloud) or `spd-say` |

## Use

| Do this | To |
| --- | --- |
| Double-tap Ctrl | Speak a task; tap Ctrl once to finish |
| `Ctrl+Alt+H` | Type a task |
| `Ctrl+Alt+P` | Pause or continue |
| Esc twice | Stop |
| **⚙** in the bar | Change permissions, language, step limit, voice and more |

From a terminal: `elo_combo toggle`, `history`, `files`, `notes`, `settings`, `pause`, `stop`, `quit`.

## How it works

1. **It looks.** The app lists the controls and text of the active window through the accessibility interface (AT-SPI). If the window
   does not expose them, it reads the text from a picture. The model can also ask for a screenshot.
2. **The model answers with short commands**, such as `click #12` or `type "hello"`. They run while the answer is still arriving.
3. **It looks again** and goes on until the task is done. You can add to the request at any time.

## More

The [guide](docs/GUIDE.md) covers [phrases without a model and macros](docs/GUIDE.md#without-a-model),
[settings](docs/GUIDE.md#settings), the [background browser](docs/GUIDE.md#background-browser),
[saving tokens](docs/GUIDE.md#saving-tokens), the [agent's folder](docs/GUIDE.md#the-agents-folder),
[problems](docs/GUIDE.md#if-something-breaks) and
[updating from hyperglide-linux](docs/GUIDE.md#updating-from-hyperglide-linux).

## Contributing

Bug reports are welcome, above all from other distributions. Run `git config core.hooksPath .githooks` once after cloning. Commits
that contain keys, passwords, your global git e-mail or paths to your home folder are then stopped. See `.githooks/check.py` for
the details and for adding your own private words.

## License

MIT, see [LICENSE](LICENSE). Based on [Hyperglide](https://github.com/Szewowsky/Hyperglide) for macOS,
which is based on [Glide](https://github.com/kendrekaran/glide). Both are under the MIT license.
[What changed for Linux](docs/GUIDE.md#compared-with-the-macos-original).
