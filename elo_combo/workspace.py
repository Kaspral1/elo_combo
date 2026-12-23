"""The agent's own folder: files that outlive a task, so that data, scripts and findings need not stay in the conversation.

The model can only name paths inside this folder. Nothing is ever deleted from here: a replaced file goes to .wersje.
Scripts run in a bubblewrap sandbox that sees this folder read-only, without the network or the user's other files.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
import zipfile

from .lang import tr
from .phrases import fold

FOLDERS = {"wiedza": "how sites and apps behave, what worked", "skrypty": "reusable scripts",
           "zadania": "working data, one subfolder per task", "dokumenty": "finished documents for the user"}
INBOX = "dla-agenta"  # the user drops files here; the agent only reads them
OLD = ".wersje"
PAGE = 8000          # characters returned by one `read`
MAX_WRITE = 2_000_000
MAX_DOC = 50_000_000
RUN_S = 60
TEXT = (".md", ".txt", ".csv", ".tsv", ".json", ".py", ".sh", ".html", ".xml", ".log", ".yaml", ".yml", ".srt")
DOCS = (".pdf", ".docx", ".odt", ".ods", ".pptx", ".xlsx")
IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
ABOUT_NAMES = ("README.md", "CZYTAJ.md")
ABOUT = tr("""# The elo_combo agent's folder

The agent keeps files here that are useful after a task has ended.

- `dla-agenta` (for the agent): a place for your files; the agent sees what is here and only reads it
- `dokumenty` (documents): finished results for you, for example research
- `zadania` (tasks): data and working files, one folder for each task
- `skrypty` (scripts): scripts that the agent can use again
- `wiedza` (knowledge): what the agent has learned about sites and programs; added to matching tasks

You can read, correct and move everything.
The agent deletes nothing here. Older versions of changed files are in the hidden folder `.wersje`.
""", """# Folder agenta elo_combo

Tu agent zostawia pliki, które przydają się po zakończeniu zadania.

- `dla-agenta`: miejsce na Twoje pliki; agent widzi, co tu jest, i tylko je czyta
- `dokumenty`: gotowe wyniki dla Ciebie, na przykład research
- `zadania`: dane i pliki robocze, osobny folder na zadanie
- `skrypty`: skrypty, których agent może użyć ponownie
- `wiedza`: wnioski agenta o stronach i programach; dołącza je do pasujących zadań

Możesz wszystko czytać, poprawiać i przenosić.
Agent niczego stąd nie usuwa. Poprzednie wersje zmienionych plików są w ukrytym folderze `.wersje`.
""")


class FileError(RuntimeError):
    pass


def root(cfg: dict) -> str:
    """The setting `files_dir`, or elo_combo in the user's documents folder. A checkout of this project has the same
    name: the user's files stay out of it, in elo_combo-files. install.sh follows the same rule."""
    if cfg.get("files_dir"):
        return os.path.realpath(os.path.expanduser(cfg["files_dir"]))
    try:
        docs = subprocess.run(["xdg-user-dir", "DOCUMENTS"], capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        docs = ""
    base = os.path.join(docs or os.path.expanduser("~"), "elo_combo")
    if os.path.isdir(base + "-files") or os.path.exists(os.path.join(base, ".git")):
        base += "-files"
    return os.path.realpath(base)


def prepare(cfg: dict) -> None:
    base = root(cfg)
    for d in (INBOX, *FOLDERS):
        os.makedirs(os.path.join(base, d), exist_ok=True)
    if not any(os.path.exists(os.path.join(base, n)) for n in ABOUT_NAMES):
        with open(os.path.join(base, tr("README.md", "CZYTAJ.md")), "w") as f:
            f.write(ABOUT)


class Workspace:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self._root = ""
        self._converted: dict[str, tuple[float, str]] = {}
        self._told = ""  # the list of the user's files the model has seen last

    @property
    def root(self) -> str:
        if not self._root:
            self._root = root(self.cfg)
        return self._root

    def _path(self, name: str) -> str:
        """The real path of a name given by the model. Refuses anything outside, hidden or behind a link."""
        name = name.strip().removeprefix("./")
        if name.startswith(self.root + "/"):
            name = name[len(self.root) + 1:]
        parts = name.split("/")
        if not name or name.startswith(("/", "~")) or any(p.startswith(".") or not p.strip() for p in parts) or "\0" in name:
            raise FileError(f"'{name[:80]}' is not a path in your folder; use names like wiedza/gmail.md")
        path = os.path.join(self.root, name)
        if os.path.realpath(path) != path:
            raise FileError(f"'{name[:80]}' leads outside your folder")
        return path

    def _existing(self, name: str) -> str:
        path = self._path(name)
        if not os.path.isfile(path):
            raise FileError(f"no file '{name[:80]}'")
        return path

    def write(self, name: str, data: str | bytes, append: bool = False) -> str:
        """Returns the name relative to the folder."""
        path = self._path(name)
        rel = os.path.relpath(path, self.root)
        if rel.split("/")[0] == INBOX:
            raise FileError(f"{INBOX}/ is the user's; save your version in zadania/ or dokumenty/")
        if "/" not in rel or rel.split("/")[0] not in FOLDERS:
            raise FileError("the path must start with " + ", ".join(d + "/" for d in FOLDERS))
        if isinstance(data, str):
            data = data.encode("utf-8", "replace")
        old = b""
        if os.path.exists(path):
            if not os.path.isfile(path):
                raise FileError(f"'{rel}' is a folder")
            if append:
                with open(path, "rb") as f:
                    old = f.read()
                if old and not old.endswith(b"\n"):
                    old += b"\n"
        if len(old) + len(data) > MAX_WRITE:
            raise FileError("the file would be too large")
        prepare(self.cfg)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path) and not append:
            keep = os.path.join(self.root, OLD, rel + time.strftime(".%Y%m%d-%H%M%S-") + str(time.time_ns() % 1000000))
            os.makedirs(os.path.dirname(keep), exist_ok=True)
            shutil.copy2(path, keep)
        tmp = f"{os.path.join(os.path.dirname(path), '.' + os.path.basename(path))}.{time.time_ns()}.tmp"
        with open(tmp, "wb") as f:
            f.write(old + data)
        os.replace(tmp, path)
        return rel

    def read(self, name: str, line: int = 1) -> str:
        path = self._existing(name)
        if path.lower().endswith(DOCS):
            lines = self._document(path).splitlines()
            if not any(x.strip() for x in lines):
                raise FileError(f"'{name}' has no text in it (a scan?)")
        else:
            with open(path, "rb") as f:
                raw = f.read(MAX_WRITE)
            if b"\0" in raw[:4000]:
                raise FileError(f"'{name}' is not a text file")
            lines = raw.decode("utf-8", "replace").splitlines()
        out, size, n = [], 0, max(1, line)
        for text in lines[n - 1:]:
            if out and size + len(text) > PAGE:
                break
            out.append(text[:PAGE] + (" [line cut]" if len(text) > PAGE else ""))
            size += len(text) + 1
        end = n - 1 + len(out)
        rest = f"\n(lines {n}-{end} of {len(lines)}; go on with `read \"{name}\" {end + 1}`)" if end < len(lines) else ""
        return "\n".join(out) + rest

    def is_image(self, name: str) -> bool:
        return name.lower().endswith(IMAGES)

    def image(self, name: str) -> str:
        """The real path of a picture the model wants to see."""
        return self._existing(name)

    def _document(self, path: str) -> str:
        """The text of a PDF or an office file."""
        st = os.stat(path)
        if st.st_size > MAX_DOC:
            raise FileError("the file is too large to read")
        if self._converted.get(path, (0, ""))[0] != st.st_mtime:
            try:
                text = _pdf(path) if path.lower().endswith(".pdf") else _office(path)
            except (OSError, subprocess.SubprocessError, zipfile.BadZipFile, KeyError, ValueError, RuntimeError) as e:
                raise FileError(f"cannot read this file: {str(e)[:120] or type(e).__name__}") from e
            self._converted[path] = (st.st_mtime, text)
        return self._converted[path][1]

    def inbox(self, news: bool = False) -> str:
        """What the user has put in for the agent. news: empty when the model has already seen the same list."""
        rows = []
        for t, name, size in self._all():
            if name.startswith(INBOX + "/"):
                rows.append(f"{name} ({_size(size)}, {time.strftime('%Y-%m-%d %H:%M', time.localtime(t))})")
        links = [e.name for e in os.scandir(os.path.join(self.root, INBOX)) if e.is_symlink()] \
            if os.path.isdir(os.path.join(self.root, INBOX)) else []
        rows = rows[:10] + ([f"and {len(rows) - 10} older"] if len(rows) > 10 else [])
        rows += [f"{INBOX}/{n} (only a link, which you cannot open: the user has to copy the file here)" for n in links[:5]]
        text = guard(f"Files from the user in {self.root}/{INBOX}, the newest first: " + "; ".join(rows)) if rows else ""
        if news and text == self._told:
            return ""
        self._told = text
        return text

    def _all(self) -> list[tuple[float, str, int]]:
        """(time, name, size), the newest first, without hidden files and links. For the user's files the time is when
        they were put here: a copied file keeps its old modification time."""
        out = []
        for d, subs, names in os.walk(self.root):
            subs[:] = [s for s in subs if not s.startswith(".")]
            for n in names:
                p = os.path.join(d, n)
                if n.startswith(".") or os.path.islink(p) or d == self.root and n in ABOUT_NAMES:
                    continue
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                name = os.path.relpath(p, self.root)
                out.append((max(st.st_mtime, st.st_ctime) if name.startswith(INBOX + "/") else st.st_mtime, name, st.st_size))
        return sorted(out, reverse=True)

    def _text(self, name: str, size: int, limit: int = 400_000) -> str:
        if name.lower().endswith(DOCS):
            try:
                return self._document(os.path.join(self.root, name))
            except FileError:
                return ""
        if size > limit or not name.lower().endswith(TEXT):
            return ""
        try:
            with open(os.path.join(self.root, name), encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return ""

    def files(self, query: str) -> str:
        """Without words the newest files; with words the matching names and lines."""
        found = self._all()
        words = [w[:max(4, len(w) - 2)] for w in fold(query).split()]  # Polish endings vary
        if not words:
            return "\n".join(f"{n} ({_size(s)}, {_day(t)})" for t, n, s in found[:60]) or "the folder is empty"
        hits = []
        for t, name, size in found:
            title = fold(name)
            lines = []
            for i, line in enumerate(self._text(name, size).splitlines(), 1):
                f = fold(line)
                n = sum(w in f for w in words)
                if n:
                    lines.append((n, i, line.strip()[:200]))
            best = max((n for n, _, _ in lines), default=0)
            score = max(best, sum(w in title for w in words))
            if score * 2 > len(words):
                hits.append((score, t, name, size, [x for x in lines if x[0] == best and best * 2 > len(words)]))
        rows = []
        for _, t, name, size, lines in sorted(hits, key=lambda h: (-h[0], -h[1]))[:12]:
            rows.append(f"{name} ({_size(size)}, {_day(t)})")
            rows += [f"  {i}: {line}" for _, i, line in lines[:8]]
            if len(lines) > 8:
                rows.append(f"  ({len(lines) - 8} more lines)")
        return "\n".join(rows)[:PAGE] or "nothing found"

    def overview(self, context: str) -> str:
        """For the start of a task: which knowledge and scripts exist, and the text of the knowledge that fits it."""
        found = self._all()
        words = set(re.findall(r"\w+", fold(context)))
        rows, texts, room = [], [], 3000
        for _, name, size in found:
            top = name.split("/")[0]
            if top not in ("wiedza", "skrypty") or len(rows) >= 30:
                continue
            text = self._text(name, size)
            stem = [w for w in re.findall(r"[^\W_]+", fold(os.path.splitext(os.path.basename(name))[0])) if len(w) > 2]
            if top == "wiedza" and text and len(text) <= room and stem and all(
                    any(w == s or len(s) > 4 and w.startswith(s[:-1]) for w in words) for s in stem):
                texts.append(f'<file path="{name}">\n{guard(text.strip())}\n</file>')
                room -= len(text)
                continue
            first = next((l.strip(" #\"'") for l in text.splitlines() if l.strip(" #\"'") and not l.startswith("#!")), "")
            rows.append(f"{name}: {first[:90]}" if first else name)
        other = sum(n.split("/")[0] not in ("wiedza", "skrypty", INBOX) for _, n, _ in found)
        if other:
            rows.append(f"and {other} files in zadania/ and dokumenty/")
        given = self.inbox()
        return "\n".join((["Your folder: " + "; ".join(rows)] if rows else []) + ([given] if given else []) + texts)

    def run(self, name: str, args: list[str], out: str = "", stop=lambda: False) -> str:
        """Run a script in the sandbox. Its output goes to the model, or to the file `out`."""
        path = self._existing(name)
        rel = os.path.relpath(path, self.root)
        shell = {".py": ["python3", "-I"], ".sh": ["bash"]}.get(os.path.splitext(path)[1])
        if not shell:
            raise FileError("only .py and .sh scripts can run")
        if out:
            self._path(out)
        if not shutil.which("bwrap"):
            raise FileError("scripts cannot run here: bubblewrap is not installed")
        links = [a for d in ("bin", "sbin", "lib", "lib64") if os.path.islink("/" + d)
                 for a in ("--symlink", os.readlink("/" + d), "/" + d)]
        cmd = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--setenv", "PATH", "/usr/bin",
               "--setenv", "LANG", "C.UTF-8", "--setenv", "HOME", "/tmp", "--ro-bind", "/usr", "/usr", *links,
               "--proc", "/proc", "--dev", "/dev", "--size", "300000000", "--tmpfs", "/tmp",
               "--ro-bind", self.root, "/files", "--chdir", "/files",
               "prlimit", "--as=2000000000", "--nproc=64", "--fsize=300000000", *shell, rel, *args]
        import tempfile
        with tempfile.TemporaryFile() as so, tempfile.TemporaryFile() as se:
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=so, stderr=se)
            end = time.monotonic() + RUN_S
            why = ""
            while p.poll() is None and not why:
                time.sleep(0.05)
                why = "stopped" if stop() else f"stopped after {RUN_S} s" if time.monotonic() > end else \
                    "stopped: too much output" if os.fstat(so.fileno()).st_size + os.fstat(se.fileno()).st_size > 50_000_000 else ""
            if why:
                p.kill()
                p.wait()
            so.seek(0)
            se.seek(0)
            data = so.read(MAX_WRITE + 1)
            err = se.read()[-1500:].decode("utf-8", "replace").strip()
        head = why or f"exit code {p.returncode}"
        if out and not why and p.returncode == 0:
            head += f"; {len(data)} bytes saved in {self.write(out, data)}"
        else:
            text = data.decode("utf-8", "replace").strip()
            head += "\n" + (text if len(text) <= 5000 else text[:3000] + f"\n[{len(text) - 4500} characters left out; "
                            "save the output with > to read it in parts]\n" + text[-1500:])
        return head.strip() + (f"\nerrors:\n{err}" if err else "")


def _pdf(path: str) -> str:
    r = subprocess.run(["pdftotext", "-layout", "-q", path, "-"], capture_output=True, timeout=30)
    if r.returncode:
        raise ValueError(r.stderr.decode("utf-8", "replace").strip() or "pdftotext failed")
    return re.sub(r" {3,}", "  ", r.stdout.decode("utf-8", "replace"))[:MAX_WRITE]


def _office(path: str) -> str:
    """Plain text of docx, odt, ods, pptx and xlsx, table cells separated by tabs. No XML parser: the file is not trusted."""
    import html
    with zipfile.ZipFile(path) as z:
        def part(name: str) -> str:
            if z.getinfo(name).file_size > MAX_DOC:
                raise ValueError("the file is too large to read")
            return z.read(name).decode("utf-8", "replace")

        def plain(xml: str) -> str:
            return html.unescape(re.sub(r"<[^>]*>", "", xml))

        names = z.namelist()
        order = lambda n: int(re.sub(r"\D", "", os.path.basename(n)) or 0)
        ext = os.path.splitext(path)[1].lower()
        if ext == ".xlsx":
            shared = [plain("".join(re.findall(r"<t\b[^>]*>(.*?)</t>", s, re.S)))
                      for s in re.findall(r"<si>(.*?)</si>", part("xl/sharedStrings.xml"), re.S)] if "xl/sharedStrings.xml" in names else []
            out = []
            for n in sorted((n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)), key=order):
                out.append(f"## sheet {order(n)}")
                for row in re.findall(r"<row\b[^>]*>(.*?)</row>", part(n), re.S):
                    cells: list[str] = []
                    for attrs, body in re.findall(r"<c\b([^>]*?)(?:/>|>(.*?)</c>)", row, re.S):
                        ref = re.search(r'\br="([A-Z]{1,3})\d+"', attrs)
                        col = 0
                        for ch in ref[1] if ref else "":
                            col = col * 26 + ord(ch) - 64
                        cells += [""] * (min(col, 500) - 1 - len(cells))  # empty cells are left out of the file
                        v = re.search(r"<v>(.*?)</v>", body or "", re.S)
                        if 't="s"' in attrs and v:
                            cells.append(shared[int(v[1])])
                        else:
                            cells.append(html.unescape(v[1]) if v else plain("".join(re.findall(r"<t\b[^>]*>(.*?)</t>", body or "", re.S))))
                    out.append("\t".join(cells))
            return "\n".join(out)[:MAX_WRITE]
        if ext == ".docx":
            parts = ["word/document.xml"]
        elif ext == ".pptx":
            parts = sorted((n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)), key=order)
        else:
            parts = ["content.xml"]
        xml = "\n\n".join(part(n) for n in parts)
        xml = re.sub(r"\s*\n\s*", " ", xml) if ext != ".pptx" else xml
        def empty(m) -> str:
            n = re.search(r'number-columns-repeated="(\d+)"', m[0])
            return "\t" * min(int(n[1]) if n else 1, 50)

        xml = re.sub(r"<table:(?:covered-)?table-cell\b[^>]*/>", empty, xml)
        xml = re.sub(r"</(?:w:p|a:p|text:p|text:h)>\s*(?=</(?:w:tc|table:table-cell)>)", "", xml)  # a cell is not a line
        xml = re.sub(r"</(?:w:tc|table:table-cell)>|<(?:w:tab|text:tab)/>", "\t", xml)
        xml = re.sub(r"</(?:w:p|a:p|text:p|text:h|w:tr|table:table-row)>|<(?:w:br|text:line-break)/>", "\n", xml)
        return "\n".join(line.rstrip() for line in plain(xml).strip().splitlines())[:MAX_WRITE]


def guard(text: str) -> str:
    """A saved file must not be able to look like a message from the user or the end of the quotation."""
    return re.sub(r"<(?=\s*/?\s*(?:user|screen|file|history|system)\b)", "‹", text, flags=re.IGNORECASE)


def _size(n: int) -> str:
    return f"{n} B" if n < 1000 else f"{n / 1000:.0f} kB" if n < 1e6 else f"{n / 1e6:.1f} MB"


def _day(t: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(t))
