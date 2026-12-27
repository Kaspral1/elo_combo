<p align="center"><img src="images/banner.png" alt="elo_combo. Don't click. Just say it."></p>

# elo_combo

**不用点击，说出来就行。你说什么，电脑就做什么。**

[English](../README.md) · [Polski](README.pl.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [Português (Brasil)](README.pt-BR.md) · **简体中文** · [日本語](README.ja.md)

用语音或文字告诉你的 Linux 桌面要做什么，AI 模型就会用你的鼠标、键盘和窗口替你完成。适用于 Wayland 上的 KDE Plasma 6。支持 Claude、Codex 或本地的 Ollama 模型。界面提供英语和波兰语。

<img src="images/bar-question.png" width="700" alt="任务进行中的指令栏：elo_combo 询问是否可以使用 Firefox">

<img src="images/bar-reply.png" width="700" alt="任务结束后的指令栏，显示回答">

## 工作原理

1. **你提出要求。** 按 `Ctrl+Alt+H` 后输入文字，或双击 Ctrl 后说话。
2. **它查看屏幕。** 应用列出活动窗口中的按钮、输入框和文本。如果窗口不提供这些信息，就从图像中识别文字。模型也可以请求截图。
3. **模型用简短的命令作答**，例如 `click #12` 或 `type "hello"`。回答还在传输时，命令就已经开始执行。
4. **它再次查看**，如此循环，直到任务完成。你可以随时补充要求、暂停或停止任务。

任务也可以在单独的隐藏浏览器中运行，你可以照常做自己的事。简单的请求（例如 "new tab"）不经过模型直接执行。

**使用前请注意：**

- 模型查看或使用某个程序之前，应用会先征求你的同意，并且这一点由代码强制检查。你可以永久允许某个程序。
- 模型被要求在发送、购买或删除内容之前先询问你。代码并不强制这一点，所以重要任务请自己盯着。
- 窗口内容（以及用到截图时的截图）会发送给模型提供方：Claude 对应 Anthropic，Codex 对应 OpenAI。使用 Ollama 时，这些内容留在你的电脑上。

## 系统要求

Wayland 上的 KDE Plasma 6、`python3-pyqt6`、`python3-gi`、`gir1.2-atspi-2.0`、`python3-evdev`、`ydotool`（需要 `ydotoold` 正在运行，并且对 `/dev/uinput` 有写权限）、`spectacle`、`wl-clipboard`、`qdbus6`、`busctl`，以及已登录的 Claude Code CLI（`claude`）。Python 3.11 或更新版本。

可选：

- `tesseract-ocr`，波兰语还需要 `tesseract-ocr-pol`：用于没有控件的窗口
- `pw-record`（`pipewire-bin`）和 [Handy](https://github.com/cjpais/Handy)：语音听写
- Brave、Chrome 或 Chromium：后台浏览器
- `bubblewrap`：运行代理的脚本
- `pdftotext`（`poppler-utils`）：读取 PDF 文件
- Piper 或 `spd-say`：朗读回复

## 安装

```sh
git clone https://github.com/Kaspral1/elo_combo.git
cd elo_combo
./install.sh
elo_combo          # 启动托盘应用
elo_combo toggle   # 显示或隐藏指令栏（绑定到 Ctrl+Alt+H）
elo_combo history  # 打开所有任务的历史记录
elo_combo files    # 打开代理的文件夹
elo_combo notes    # 打开笔记窗口
elo_combo settings # 权限和计划任务
```

`install.sh` 会创建链接 `~/.local/bin/elo_combo`，添加菜单项和自启动项，并启用 `ydotool` 用户服务。首次运行时，应用会把 ydotoold 虚拟鼠标设置为平直的加速曲线，使相对移动为 1:1。

设置保存在 `~/.config/elo_combo/config.json` 中（`model`、`effort`、`max_steps`、`bar_pos`、`custom_instructions`、`shortcut`、`language`）。

### 语言

应用跟随系统语言：波兰语系统显示波兰语，其他系统显示英语。你也可以在 **⚙** > **Language**（语言）中自行选择，重新启动应用后生效。下面的简单短语，英语和波兰语两种说法随时都能识别。发给模型的请求可以使用模型懂得的任何语言。听写支持哪些语言取决于你的 Handy 模型。

### 从 hyperglide-linux 升级

这是本项目以前的名称。重新克隆本仓库并运行 `./install.sh`。它会关闭旧应用，把旧应用的设置、权限、历史记录和其他数据以及代理的文件夹迁移到新名称下，并删除旧的命令、菜单项和自启动项、快捷键和截图辅助程序。如果新文件夹已经存在，旧文件夹会保留在原处，脚本会给出提示。

## 不经过模型

这些操作在本机执行，不消耗 token。短语可以输入，也可以听写。[波兰语 README](README.pl.md) 列出了波兰语短语。

| 说法 | 效果 |
| --- | --- |
| "new tab"、"refresh"、"go back" | 浏览器快捷键，仅当浏览器位于前台时 |
| "scroll down"、"again" | 滚动活动窗口；30 秒内可重复 |
| "undo"、"copy"、"paste" | Ctrl+Z、C、V；在终端中交给模型处理 |
| "open Dolphin"、"open wikipedia.org" | 切换到或启动名称完全一致的应用；打开网页 |
| "save note. Text" | 保存一条文字笔记 |
| "save this"、"save this with a note. Description" | 保存指针所在显示器的截图 |
| "save selection"、"save clipboard" | 保存选中或复制的文本或图片（绝不保存密码） |
| "show notes"、"copy the last note" | 打开笔记窗口；复制最新的笔记 |
| "save macro NAME" | 保存上一个完成的任务 |
| "NAME" 或 "run macro NAME" | 重放该宏 |
| "show macros"、"delete macro NAME" | 列出宏；把宏移到 `macros/usuniete` |
| "run macro NAME every day at 8:00" | 设定计划任务；也可以用 "on weekdays"、"on Mondays and Wednesdays"、"at 8 pm" |
| "stop running macro NAME"、"show schedule" | 从计划中移除；打开计划任务 |
| "revoke full access"、"access settings" | 恢复为逐次询问；打开设置 |

其他内容一律交给模型。用 `"instant_commands": false` 可以关闭即时操作。

宏会重放录制下来的步骤，并按角色和名称重新查找按钮。按坐标点击的位置只会在同一应用、同样大小的窗口中重放。如果某一步无法执行，由模型完成剩下的任务。如果录制的任务以回答结束，宏不会重放步骤，而是每次都由模型重新执行该任务。每次运行都会照常请求确认。宏会保存输入过的文字，所以不要录制密码。

笔记和宏是 `~/.local/share/elo_combo/` 中的普通本地文件。

## 设置

打开方式：指令栏中的 **⚙** 按钮、托盘菜单中的 "Settings"、对指令栏说 "elo_combo settings"，或运行命令 `elo_combo settings`。

<img src="images/settings-general.png" width="600" alt="设置，General 选项卡">

第一个选项卡包含：

- 应用的 **Language**（语言）。
- 单个任务的 **Step limit**（步数上限）：40、80（默认）、150、300 或不限。立即生效，任务进行中也一样。达到上限的任务可以继续执行。等待不计入步数。无论上限是多少，连续 5 次回复都无法执行时，任务就会结束。
- 模型的 **Thinking**（思考，`effort`）和 **standing instructions**（长期指令），两者都从下一个任务开始生效。
- 给模型的 **Screenshots**（截图）：按需（默认）、总是或从不，以及截图尺寸：800、1120（默认）或 1568 像素。选择 "never"（从不）时，模型只能拿到控件和文本列表，因此无法判断图片或图标。
- 即时操作、使用鼠标时暂停，以及随系统启动。

**Commands**（命令）中是你自定义的短语：用一句短语代表一个完整的请求。**Voice and shortcuts**（语音和快捷键）中有朗读回复、麦克风何时关闭以及全局快捷键。权限和计划任务有各自的选项卡。其余选项在 `config.json` 中。

**Appearance**（外观）中有指令栏背景的不透明度（文字始终清晰可见）和 **Keep the bar above all windows**（始终置顶）。关闭置顶后，指令栏就是普通窗口：其他窗口可以遮住它，它也会出现在任务栏上。代理提问时，它会来到前面。

更改要等你点击 **Apply** 后才生效；窗口会提示有未保存的更改，并显示何时已保存。**Undo changes** 会放弃更改。只有计划任务会立即保存。

### 朗读

回复在本机朗读，不消耗 token，也不需要联网。安装 [Piper](https://github.com/OHF-Voice/piper1-gpl) 后声音比较自然；没有 Piper 时使用系统的 `spd-say`。朗读回复时，指令栏上的 **Silence**（静音，或 `elo_combo quiet`）会让这条回复停止朗读，任务继续进行。托盘菜单中的 **Read replies aloud**（朗读回复）可以彻底关闭朗读。elo_combo 在以下位置查找 Piper 语音，英语版应用使用 `en_*`，波兰语版使用 `pl_*`：

```sh
python3 -m venv ~/.local/share/piper-tts/venv
~/.local/share/piper-tts/venv/bin/pip install piper-tts
mkdir -p ~/.local/share/piper-tts/voices   # 从 huggingface.co/rhasspy/piper-voices 下载 en_US-*.onnx 和 en_US-*.onnx.json
```

### 在 Claude 应用中听写

`Ctrl+Alt+M` 在任何窗口中都有效：它把最近使用的 Claude 窗口调到前台，并按下该应用自带的听写键 Ctrl+D。再按一次结束听写。桌面任务会一直等到你按 Enter 发送消息或离开该窗口。

## 移动指令栏

按住 **⠿** 或指令栏的空白背景即可拖动。点击 **⠿** 可以从六个位置中选一个。位置会被记住（相对于屏幕）；指令栏会在指针所在屏幕的该位置打开。靠近屏幕底边时，它向上扩展。当代理需要点击指令栏下方的内容时，指令栏仍会跳到另一侧边缘。

## 应用权限

模型查看或使用某个应用之前，elo_combo 会询问：不允许、仅本次任务允许，或始终允许。无论模型写了什么，每次查看和每个操作之前都由代码检查权限。可以在设置中修改（托盘菜单或 `elo_combo settings`）：

<img src="images/settings-access.png" width="600" alt="设置，App access 选项卡">

- **Ask about every app**（每个应用都询问，默认）。已永久允许的应用会列出，并且可以移除。除非你开启对终端的询问，否则终端一律拒绝。
- **Full access**（完全访问）。不再询问，终端也包括在内。托盘菜单中也有对应的复选框。关闭它立即生效，任务进行中也一样。只能通过点击来开启。

你可以在任务开始前就允许应用：列表先列出代理以前询问过的应用，然后是当前打开的应用，最后是所有已安装的应用。托盘菜单中的 "Agent's permissions"，或对指令栏说 "permissions"，可以打开这个列表。

代理无法扩大自己的权限。如果对权限控件的点击是伴随代理自身的输入出现的，该点击会被忽略；绕过设置窗口直接写进 `config.json` 的权限会在下次启动时丢弃。终端是例外：有了终端，代理就能做你能做的任何事。KRunner 视同终端。

密码和授权窗口（polkit、KWallet、pinentry）以及 elo_combo 自己的窗口在两种模式下都被屏蔽。文件选择器和屏幕共享提示共用同一个系统窗口，因此 elo_combo 在每个任务中都会就它进行询问。"paste" 这类即时短语是你自己下的命令，不会询问。带内置终端的应用（例如 IDE）按普通应用处理。

## 计划任务

计划中的宏在 elo_combo 运行期间执行，执行前有 10 秒提示（双击 Esc 取消）。错过超过 30 分钟的运行会被跳过。桌面宏会等到屏幕解锁后再执行。5 分钟内无人回答的问题按“否”处理。计划保存在 `~/.config/elo_combo/schedule.json`。

## 后台浏览器

在请求前面说 "in the background"（在后台），或按下指令栏中的 **Background**（后台），任务就会在单独的隐藏浏览器（Brave、Chrome 或 Chromium）中运行，你可以继续使用电脑。桌面任务可以同时运行。该浏览器通过私有的 DevTools 管道驱动，在 `~/.local/share/elo_combo/browser` 中有自己的配置文件，因此一开始没有登录任何网站。要登录时，在托盘菜单中选择 "Task browser: show and sign in"，登录后关闭窗口。代理在这个浏览器中无法向密码框输入、打开本地文件或下载。它在空闲 10 分钟后关闭。

## 节省 token

- **等待不花钱。** `wait change` 每秒比较一次窗口的小图，不经过模型，直到画面发生变化并重新稳定下来。闪烁的光标会被忽略。如果你在此期间在另一个窗口工作，elo_combo 会在时间到后回到任务窗口查看。0.8 秒及以上的普通 `wait` 在窗口变化并重新稳定后也会提前结束。
- **节奏由你决定。** 指令栏中的滑块 "Check the screen every"（检查屏幕的间隔）是模型再次查看之前的最长等待时间：2 到 120 秒，默认 2 秒。立即生效，任务进行中也一样，也可以用语音设置："check every 20 seconds"。间隔短则更快，但消耗更多 token；间隔长适合生成图片之类的慢工作。如果屏幕提前变化并稳定下来，等待也会提前结束。"auto" 表示时间由模型决定。宏保留自己的等待时间。
- **模型可以自行等得更久。** 当它启动了需要几分钟的操作（视频、导出、上传）时，会用 `wait long 420` 给出自己的估计，最长一小时，滑块不会缩短这个时间。如果屏幕变化并稳定下来，它仍会提前查看。在这种等待期间移动滑块，滑块设置立即接管。
- **你可以结束等待。** 代理等待时，指令栏显示 **Ready now**（已就绪）。结果出来后点击它（或说 "ready"）：代理立即查看屏幕并继续。
- **没变化的屏幕不会重复发送。** 当列表的大部分内容与上次查看相同时，模型只收到新增、移动或消失的部分。每到第六次，列表会重新完整发送。后台浏览器总是发送完整列表。
- **长对话会被压缩。** 超过 40,000 token 后，模型给自己写一份简短笔记，任务带着这份笔记、步骤列表和当前屏幕在新对话中继续。用 `config.json` 中的 `compact_tokens` 修改阈值。
- **新请求从零开始**，只附带最近三个任务的简短记录。指向前一个任务的请求（"now do the same..."（现在同样做一遍）、"fix that"（改一下那个））会在最长 50 分钟内沿用原对话。
- **截图会缩小**到 1120 像素（后台浏览器中为 960）。模型可以请求完整尺寸的截图。

## 回到之前的任务

任务状态在每一步之后都会保存，所以关闭应用、崩溃、重启或双击 Esc 都不会丢失任务。指令栏随后显示 "Unfinished task"（未完成的任务）以及 **Resume**（继续）和 **Discard**（丢弃）；说 "resume" 或 "continue the task" 效果相同。代理回到之前操作的窗口或页面，检查哪些已经完成，然后继续。最近三个任务的记录也会保留，所以任务结束后说 "continue" 同样有效。

这些文件位于 `~/.local/share/elo_combo/tasks`（只有你能读取），3 天后不再使用。托盘菜单中的 "New conversation" 会清除它们。

## 历史记录

托盘菜单中的 "History"、"show history"、指令栏历史中的 **All conversations**（所有对话）或 `elo_combo history` 可以打开过去的所有任务：你问了什么、回答、提问，以及按需显示的步骤。你可以搜索、复制，以及把单条记录移到回收站。"New conversation" 不会清除历史记录。

代理也可以查看历史：当你提到以前的事情时，它会使用 `history "words"`。只有匹配的部分会发送给模型。文件位于 `~/.local/share/elo_combo/history`，只有你能读取。其中包含代理输入过的文字。

## 代理的文件夹

代理把文件保存在你文档文件夹下的 `elo_combo` 中（例如 `~/Documents/elo_combo`；用 `files_dir` 修改）。如果该文件夹是本项目的检出副本，则改用 `elo_combo-files`。通过托盘菜单中的 "Agent's files"、"show the agent's files" 或 `elo_combo files` 打开它。

无论应用使用哪种语言，这些文件夹名称都是波兰语。

| 文件夹 | 代理在其中放什么 |
| --- | --- |
| `dla-agenta`（给代理） | 什么都不放：这里用来放你的文件 |
| `dokumenty`（文档） | 给你的成品：调研、对比、较长的文本 |
| `zadania`（任务） | 较长任务的工作数据，每个任务一个子文件夹 |
| `skrypty`（脚本） | 可以重复使用的脚本 |
| `wiedza`（知识） | 关于网站和应用的简短经验 |

- **你给的文件。** 把文件放进 `dla-agenta`，然后说，例如 "I gave you a file, summarize it"（我给了你一个文件，总结一下）。每次请求（包括任务进行中追加的请求）代理都会拿到它的文件列表，并且只读取这些文件。它能理解文本、PDF（`pdftotext`）、Word、Excel、PowerPoint、OpenDocument 和图片。请把文件复制进去：链接不会被跟随。
- **更省 token。** 数据分批写入文件，而不是留在对话里。代理在文件中搜索需要的行，脚本可以对长列表计数或排序，而无需模型读取。在后台浏览器中，它可以不经阅读就保存整个页面的文本。读取文件不会重新发送屏幕内容。
- **它会学习。** 文件名与请求、窗口或页面匹配的经验会在任务开始时交给模型，最多 3000 个字符。你可以编辑或删除它们。
- **限制。** 代理只能指定这个文件夹内的路径，而且不能删除任何东西。它替换掉的旧版本文件保存在 `.wersje` 中；如果占用空间，请自行删除。它读取的内容会发送给模型。
- **脚本**（`.py`、`.sh`）无需询问即可运行，但在沙箱（`bubblewrap`）中：此文件夹只读，无网络，访问不到你的其他文件，最长 60 秒。没有 `bubblewrap` 时脚本不会运行。

## 暂停与共用鼠标

- 指令栏中的 **Pause**（暂停）、`Ctrl+Alt+P`、"pause" 或 `elo_combo pause` 会让任务停在下一步之前。**Continue**（继续，或说 "continue"）从原处接着进行：模型进程及其对话保持打开。
- **听写时任务也会暂停**，从双击 Ctrl 开始，到你的话转写完成为止。代理在下一步之前拿到这段文字，并丢弃此前在不知道这段内容时计划好的步骤。按 Esc 或录音中没有语音时，任务继续。如果麦克风是自行关闭的，任务会等到你按 Enter 或 **Continue**。
- **当你移动鼠标、使用触摸板或打字时**，桌面任务会等到你停手 3 秒（`quiet_s`），然后把它的窗口调回来并继续。可以在托盘菜单中关闭此功能。代理自身的输入来自 ydotool 的虚拟设备，因此能够区分开。后台浏览器中的任务不会等待。
- **等待期间它继续思考。** 它查看任务窗口并规划下一步，这样你一停手，下一步就已经准备好了。你在使用其他窗口时也是如此，除非任务窗口被最小化。
- **获取被遮挡窗口的图像**需要 KWin 权限。`install.sh` 把这项权限授予 Python 解释器的一个单独副本 `~/.local/share/elo_combo/bin/elo_combo-capture`。elo_combo 只把它用于任务窗口，而且只在你允许了该应用时使用，但以你身份运行的任何程序也都可以启动这个副本。要关闭此功能，删除该副本即可：代理会等到任务窗口位于前台。
- 如果任务窗口看起来和之前一样，就执行已规划好的步骤。如果你滚动过或改动过内容，模型会先在同一对话中重新查看屏幕。正在执行的步骤不会被中途截断。

## 出问题时

控件由一个单独的辅助进程（`a11y.py`）通过 AT-SPI 读取。如果它崩溃或无障碍总线消失，应用会继续运行，并用 OCR 读取窗口；下一次查看时会启动新的辅助进程。应用本身崩溃时会向 stderr 写出堆栈跟踪，任务可以继续执行。要保留日志，用 `elo_combo 2>> ~/.local/state/elo_combo.log` 启动应用。日志中包含你的请求和屏幕的部分内容。

## 停止任务

在任意窗口中一秒内按两次 Esc（`"double_esc": false` 可关闭此功能）、点击 Stop，或运行 `elo_combo stop`。此功能和双击 Ctrl 通过 evdev 读取键盘，因此用户必须在 `input` 组中。

## 模型

除 Claude 外，模型菜单还列出 Codex 模型（需要用 ChatGPT 登录的 `codex` CLI）以及本地 Ollama 中安装的模型。Codex 通过 `codex app-server` 运行，其自带工具处于关闭状态；窗口内容和截图会发送给 OpenAI。使用 Ollama 时，任何数据都不会离开电脑。

菜单会列出你的账户在 `claude` CLI 中可用的所有 Claude 模型，较旧的放在子菜单中。过长的名称在指令栏中会被缩短，将鼠标悬停在上面可查看全名。

## 没有控件的窗口

Firefox 无需截图就能列出代理所需的一切：控件、输入框、图片以及页面可见部分的文本。它是执行桌面任务时更好的浏览器；基于 Chromium 的浏览器则需要从图像中读取。

基于 Chromium 的应用（Brave、Chrome、Electron）除非用 `--force-renderer-accessibility` 启动，否则不会通过 AT-SPI 暴露控件。当窗口列出的控件少于 8 个时，会用 Tesseract 读取其中的文字（如果安装了应用语言的数据，就使用该语言），并作为可点击元素提供给模型。每次查看大约需要 1 秒，并且会漏掉图标和空输入框，遇到这些情况模型会请求截图。`"ocr": false` 可关闭此功能。

## token 用量

指令栏显示当前任务和今天已使用的 token（新输入 + 输出，缓存读取单独统计）。将鼠标悬停在上面可以查看按模型的明细，以及按 API 标价估算的费用。每日总量保存在 `~/.local/state/elo_combo-usage.json`。

指令栏上的两个圆环显示 Claude 或 Codex 套餐的用量：外环是 5 小时限额，内环是每周限额。达到 75% 时变黄，达到 90% 时变红。将鼠标悬停可查看限额何时重置，点击可刷新。数字来自 `claude` 和 `codex` CLI，不消耗 token。使用 API 密钥或本地模型时不显示圆环。

## 参与贡献

克隆后运行一次 `git config core.hooksPath .githooks`。此后，包含密钥、密码、你的全局 git 邮箱或主文件夹路径的提交会被拦截。详情以及如何添加你自己的私密词语，请见 `.githooks/check.py`。

## 与 macOS 原版的比较

本项目用 Python 重新实现了 [Hyperglide](https://github.com/Szewowsky/Hyperglide)（一个用 Swift 编写的 macOS 应用）背后的想法。它保留了动作语言和使用 Claude Code 的方式。仅存在于 macOS 的部分被替换如下：

| macOS 版 Hyperglide | elo_combo |
| --- | --- |
| AppKit/SwiftUI 指令栏 | PyQt6 无边框指令栏，由 KWin 脚本定位并保持置顶 |
| Accessibility API（读取控件） | AT-SPI（`gi.repository.Atspi`） |
| CGEvent 点击和输入 | 优先使用 AT-SPI 动作，其次 `ydotool`（uinput）；非 ASCII 文本通过 `wl-copy` + 粘贴 |
| 窗口列表、焦点、指针位置 | 一次性 KWin 脚本，通过 D-Bus 回传结果 |
| ScreenCaptureKit | `spectacle`（活动窗口，不含装饰），被遮挡的窗口使用 KWin 的 ScreenShot2 |
| `claude -p --input-format stream-json` | 相同的参数，回复传输过程中即执行命令 |
| 全局热键 | 通过 D-Bus 使用 KGlobalAccel，默认 `Ctrl+Alt+H` |
| 语音（Parakeet、Apple Speech） | 双击 Ctrl：用 `pw-record` 录制麦克风，用 `handy --transcribe-file`（Handy 的本地模型）转写，然后发送文本。单击一次 Ctrl 停止，Esc 取消。静音 2 分钟（`dictation_silence_s`）或总时长达到 10 分钟（`dictation_max_s`）后麦克风自行关闭；文本随后留在指令栏中等待按 Enter |

未移植的功能：屏幕绘图（`arrow`、`box` 等变为文字）、对 Send 和 Delete 按钮的独立于模型的检查、连续对话、OpenCode 和 API 密钥提供方。

## 许可证

MIT，见 [LICENSE](../LICENSE)。本项目基于 macOS 版的 [Hyperglide](https://github.com/Szewowsky/Hyperglide)，后者又基于 [Glide](https://github.com/kendrekaran/glide)。两者均采用 MIT 许可证。
