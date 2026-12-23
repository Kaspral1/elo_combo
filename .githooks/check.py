"""Stops a commit that would publish something private. Turn it on once per clone: git config core.hooksPath .githooks

It checks the lines being added, the file names, the author and the commit message. Your global git e-mail and your home
folder count as private. More words, kept out of the repository: git config --add hooks.private "WORD"
It knows common shapes only, so still read `git diff --cached`. For a false alarm: git commit --no-verify
"""
import os
import re
import subprocess
import sys

SECRETS = [(name, re.compile(rx)) for name, rx in (
    ("klucz prywatny", r"-----BEGIN [A-Z ]*PRIVATE KEY"),
    ("klucz API", r"\bsk-[A-Za-z0-9_-]{16,}|\bAIza[A-Za-z0-9_-]{30,}|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\bhf_[A-Za-z0-9]{30,}"),
    ("token", r"\bgh[opusr]_[A-Za-z0-9]{20,}|\bgithub_pat_\w{20,}|\bglpat-[\w-]{20,}|\bxox[abprs]-[\w-]{10,}|\beyJ[\w-]{15,}\.[\w-]{10,}"),
    ("hasło w adresie", r"://[^\s/:@\"'{}<>]+:[^\s/@\"'{}<>]{3,}@"))]
# password = "...": a value without spaces that is not just the word itself
ASSIGNED = re.compile(r"""(?i)([\w-]*(?:passw(?:or)?d|passphrase|secret|token|api[_-]?key|haslo|hasło)[\w-]*)["']?\s*[:=]\s*["']([^\s"']{8,})["']""")
ENV = re.compile(r"(?i)^\s*(?:export\s+)?[A-Z0-9_]*(?:PASSWORD|SECRET|TOKEN|API_?KEY)\s*=\s*[^\s\"'$({]{8,}\s*$")
FILES = re.compile(r"(?i)(^|/)(session-logs|\.claude|\.ssh)/|(^|/)(\.env(\.(?!example$|sample$)[^/]*)?|id_(rsa|dsa|ecdsa|ed25519)|credentials\.json)$"
                   r"|\.(pem|key|p12|pfx|kdbx|log)$")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def config(*args: str) -> list[str]:
    r = subprocess.run(["git", "config", *args], capture_output=True, text=True)
    return [x for x in r.stdout.splitlines() if x.strip()]


def private() -> list[tuple[str, str]]:
    out = [("słowo z hooks.private", w) for w in config("--get-all", "hooks.private")]
    out += [("prywatny e-mail", m) for m in config("--global", "--get-all", "user.email") if not m.endswith("noreply.github.com")]
    home = os.path.expanduser("~").rstrip("/")
    return out + ([("ścieżka do folderu domowego", home + "/")] if home.count("/") > 1 else [])


def problems(text: str, words) -> list[str]:
    found = [name for name, rx in SECRETS if rx.search(text)]
    if any(m[2].lower() not in m[1].lower() for m in ASSIGNED.finditer(text)) or ENV.search(text):
        found.append("hasło lub klucz wpisany na stałe")
    return found + [name for name, w in words if w.lower() in text.lower()]


def added():
    """(file, line number, text) of every line the commit adds"""
    diff = git("-c", "core.quotePath=false", "diff", "--cached", "--unified=0", "--no-color", "--no-ext-diff", "--no-textconv",
               "--no-renames", "--src-prefix=a/", "--dst-prefix=b/")
    path, n, old, new = "", 0, 0, 0
    for line in diff.split("\n"):
        if old and line.startswith("-"):
            old -= 1
        elif new and line.startswith("+"):
            yield path, n, line[1:]
            n, new = n + 1, new - 1
        elif m := re.match(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line):
            old, n, new = int(m[1] or 1), int(m[2]), int(m[3] or 1)
        elif line.startswith("+++ "):
            path = line[4:].removeprefix("b/").rstrip("\t")


def main(argv: list[str]) -> int:
    words, bad = private(), []
    if argv[1:]:  # commit-msg
        with open(argv[1], encoding="utf-8", errors="replace") as f:
            text = f.read().split("\n# ------------------------ >8 ------------------------")[0]
        bad = [f"opis commita: {p}" for line in text.split("\n") if not line.startswith("#") for p in problems(line, words)]
    else:
        for name in git("diff", "--cached", "--name-only", "--no-renames", "--diff-filter=d", "-z").split("\0"):
            if name and FILES.search(name):
                bad.append(f"{name}: takiego pliku nie wysyłamy")
            bad += [f"{name}: w nazwie pliku: {p}" for p in problems(name, words)]
        bad += [f"{path}:{n}: {p}" for path, n, text in added() for p in problems(text, words)]
        for who in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
            bad += [f"autor commita ({who}): {p}" for p in problems(git("var", who), words)]
    if bad:  # never print the secret itself
        print("Commit zatrzymany, bo może ujawnić prywatne dane:\n  " + "\n  ".join(dict.fromkeys(bad)), file=sys.stderr)
        print("Usuń je i dodaj plik ponownie. Fałszywy alarm: git commit --no-verify", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
