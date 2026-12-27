"""Bridge to KWin (KDE Plasma 6, Wayland).

On Wayland a normal client cannot ask where windows are, which one is active, or where
the pointer is. KWin scripts can. We load a tiny one-shot script through
org.kde.kwin.Scripting; it calls back into our D-Bus service with a JSON result.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
import uuid

from PyQt6.QtCore import QObject, pyqtSlot, pyqtClassInfo
from PyQt6.QtDBus import QDBusConnection

SERVICE = "org.elo_combo.App"
PATH = "/Bridge"
IFACE = "org.elo_combo.App.Bridge"
OLD_SERVICE = "org.hyperglide.Linux"  # the app before it was renamed
QDBUS = next((x for x in ("qdbus6", "qdbus-qt6") if shutil.which(x)), "qdbus6")  # the name differs between distributions
BAR = "elo_combo"  # title and window class of the bar; the title alone may also be a folder open in a file manager

_pending: dict[str, tuple[threading.Event, list]] = {}
_lock = threading.Lock()
RUNTIME_DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "elo_combo")
os.makedirs(RUNTIME_DIR, mode=0o700, exist_ok=True)
_script_lock = threading.Lock()


@pyqtClassInfo("D-Bus Interface", IFACE)
class _Receiver(QObject):
    def __init__(self, on_command=None):
        super().__init__()
        self.on_command = on_command

    @pyqtSlot(str, str)
    def report(self, token: str, payload: str) -> None:
        with _lock:
            entry = _pending.get(token)
        if entry:
            entry[1].append(payload)
            entry[0].set()

    @pyqtSlot(str)
    def command(self, name: str) -> None:  # used by `elo_combo toggle` etc.
        if self.on_command:
            self.on_command(name)


_receiver: _Receiver | None = None


def register_service(on_command) -> bool:
    """Register our D-Bus service. Returns False if another instance owns it."""
    global _receiver
    bus = QDBusConnection.sessionBus()
    if not bus.registerService(SERVICE):
        return False
    _receiver = _Receiver(on_command)
    bus.registerObject(PATH, _receiver, QDBusConnection.RegisterOption.ExportAllSlots)
    return True


def quit_old(wait: float = 10.0) -> bool:
    """Close a running copy from before the rename: two would both use the mouse. False: it is still running."""
    bus = QDBusConnection.sessionBus().interface()

    def running() -> bool:
        return bool(bus.isServiceRegistered(OLD_SERVICE).value())
    if not running():
        return True
    subprocess.run(["busctl", "--user", "call", OLD_SERVICE, PATH, OLD_SERVICE + ".Bridge", "command", "s", "quit"],
                   capture_output=True, timeout=5)
    end = time.monotonic() + wait
    while running() and time.monotonic() < end:
        time.sleep(0.2)
    return not running()


def _qdbus(*args: str) -> str:
    r = subprocess.run([QDBUS, "org.kde.KWin", *args], capture_output=True, text=True, timeout=5)
    return r.stdout.strip()


def run_script(body: str, timeout: float = 3.0):
    """Run JS in KWin. `body` must call `reply(value)` exactly once. Returns the value."""
    token = uuid.uuid4().hex[:12]
    name = "elo_combo_" + token
    js = (
        "function reply(v){callDBus('%s','%s','%s','report','%s',JSON.stringify(v===undefined?null:v));}\n"
        "try {\n%s\n} catch (e) { reply({error: String(e)}); }\n"
    ) % (SERVICE, PATH, IFACE, token, body)
    with _script_lock:
        return _run(js, token, name, timeout)


def _run(js, token, name, timeout):
    path = os.path.join(RUNTIME_DIR, "script.js")
    with open(path, "w") as f:
        f.write(js)
    ev = threading.Event()
    box: list = []
    with _lock:
        _pending[token] = (ev, box)
    try:
        sid = _qdbus("/Scripting", "org.kde.kwin.Scripting.loadScript", path, name)
        if not sid or sid == "-1":
            raise RuntimeError("KWin refused the script")
        # Don't run /Scripting/Script{sid}: KWin derives ids from the script count, so after another
        # script is unloaded the id can point at an older script. start() runs only scripts not yet running.
        _qdbus("/Scripting", "org.kde.kwin.Scripting.start")
        if not ev.wait(timeout):
            raise TimeoutError("KWin script timed out")
        return json.loads(box[0])
    finally:
        with _lock:
            _pending.pop(token, None)
        _qdbus("/Scripting", "org.kde.kwin.Scripting.unloadScript", name)


_WIN_JS = """
function g(r){return r?{x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)}:null;}
function info(w){ if(!w) return null; return {id:String(w.internalId), caption:w.caption, cls:String(w.resourceClass),
  name:String(w.resourceName), pid:w.pid, frame:g(w.frameGeometry), client:g(w.clientGeometry||w.frameGeometry),
  normal:!!w.normalWindow, minimized:!!w.minimized, desktopWin:!!w.desktopWindow, dock:!!w.dock,
  output: w.output ? String(w.output.name) : ""}; }
"""


def is_bar(w: dict | None) -> bool:
    return bool(w) and w.get("caption") == BAR and str(w.get("cls", "")).lower() == BAR


BAR_JS = """
function isBar(w){ return !!w && w.caption=="%s" && String(w.resourceClass).toLowerCase()=="%s"; }
""" % (BAR, BAR)

_SCREEN_JS = """
function screenAt(x,y){ for (var i=0;i<workspace.screens.length;i++){ var s=workspace.screens[i].geometry;
  if(x>=s.x&&x<s.x+s.width&&y>=s.y&&y<s.y+s.height) return s; }
  return workspace.screens[0].geometry; }
"""


def state():
    """Active window, pointer position, screens and the list of normal windows."""
    return run_script(_WIN_JS + BAR_JS + """
var ws = workspace.windowList(); var list=[];
for (var i=0;i<ws.length;i++){ var w=ws[i]; if(w.normalWindow && !w.skipTaskbar && !isBar(w)) list.push(info(w)); }
var scr=[]; for (var i=0;i<workspace.screens.length;i++){ var s=workspace.screens[i]; scr.push({name:String(s.name), geo:g(s.geometry)}); }
reply({active: info(workspace.activeWindow), cursor:{x:Math.round(workspace.cursorPos.x), y:Math.round(workspace.cursorPos.y)},
       screens: scr, windows: list});
""")


def activate(window_id: str) -> bool:
    r = run_script(_WIN_JS + """
var ws = workspace.windowList(); var ok=false;
for (var i=0;i<ws.length;i++){ if(String(ws[i].internalId)==%s){ if(ws[i].minimized) ws[i].minimized=false; workspace.activeWindow=ws[i]; ok=true; } }
reply(ok);
""" % json.dumps(window_id))
    return bool(r)


def activate_matching(text: str):
    """Activate the first normal window whose class, name or caption contains `text`."""
    return run_script(_WIN_JS + """
var q=%s.toLowerCase(); var ws=workspace.windowList(); var best=null;
for (var i=0;i<ws.length;i++){ var w=ws[i]; if(!w.normalWindow) continue;
  var c=String(w.resourceClass).toLowerCase(), n=String(w.resourceName).toLowerCase(), t=String(w.caption).toLowerCase();
  if(c==q||n==q){best=w;break;} if(!best && (c.indexOf(q)>=0||n.indexOf(q)>=0||t.indexOf(q)>=0)) best=w; }
if(best){ if(best.minimized) best.minimized=false; workspace.activeWindow=best; }
reply(info(best));
""" % json.dumps(text))


def activate_top(cls: str) -> str:
    """Bring forward the window used last whose class starts with `cls`. Returns its id."""
    return run_script(_WIN_JS + """
var ws=workspace.stackingOrder, best=null;
for (var i=0;i<ws.length;i++){ var w=ws[i]; if(w.normalWindow && String(w.resourceClass).toLowerCase().indexOf(%s)==0) best=w; }
if(best){ if(best.minimized) best.minimized=false; workspace.activeWindow=best; }
reply(best ? String(best.internalId) : "");
""" % json.dumps(cls.lower())) or ""


TOP = {"x": 0.5, "edge": "top", "gap": 12}  # the place of the bar until the user moves it


def place_bar(pos: dict | None = None, stay: bool = False, on_top: bool = True) -> None:
    """Move our own bar to its place on the screen with the pointer, or on its own screen (stay).
    pos: x is a share of the free width, gap the distance from the top or bottom edge.
    on_top: above all windows and on every desktop; otherwise an ordinary window with a place on the taskbar."""
    p = {**TOP, **(pos or {})}
    run_script(_WIN_JS + _SCREEN_JS + BAR_JS + """
var ws=workspace.windowList(), cp=workspace.cursorPos, p=%s;
for (var i=0;i<ws.length;i++){ var w=ws[i]; if(isBar(w)){
  var f=w.frameGeometry, s=%s ? screenAt(f.x+f.width/2, f.y+f.height/2) : screenAt(cp.x, cp.y);
  var top=%s;
  if(w.keepAbove!=top){ w.keepAbove=top; w.onAllDesktops=top; }
  w.skipTaskbar=top; w.skipSwitcher=top; w.skipPager=top;
  var free=Math.max(0, s.height-f.height), y=Math.min(free, Math.max(0, p.gap));
  w.frameGeometry={x:Math.round(s.x+(s.width-f.width)*p.x), y:Math.round(s.y+(p.edge=="bottom" ? free-y : y)), width:f.width, height:f.height}; } }
reply(true);
""" % (json.dumps(p), "true" if stay else "false", "true" if on_top else "false"))


def where_is_bar():
    """{"moving": is the user dragging it, "pos": its place in the form place_bar takes}, None without a bar"""
    return run_script(_WIN_JS + _SCREEN_JS + BAR_JS + """
var ws=workspace.windowList(), r=null;
for (var i=0;i<ws.length;i++){ var w=ws[i]; if(isBar(w)){
  var f=w.frameGeometry, s=screenAt(f.x+f.width/2, f.y+f.height/2);
  var top=f.y-s.y, bottom=s.y+s.height-f.y-f.height, free=s.width-f.width;
  r={moving:!!w.move, pos:{x: free>0 ? Math.min(1, Math.max(0, (f.x-s.x)/free)) : 0.5, edge: top<=bottom ? "top" : "bottom",
     gap: Math.max(0, Math.round(Math.min(top, bottom)))}}; } }
reply(r);
""")


def call_bar(raise_it: bool) -> None:
    """For a bar that is an ordinary window and may be covered: bring it forward without the keyboard focus, or only
    mark it on the taskbar."""
    run_script(BAR_JS + """
var ws=workspace.windowList();
for (var i=0;i<ws.length;i++){ var w=ws[i]; if(isBar(w) && workspace.activeWindow!=w){
  if(%s){ if(w.minimized) w.minimized=false; workspace.raiseWindow(w); }
  w.demandsAttention=true; } }
reply(true);
""" % ("true" if raise_it else "false"))


def activate_bar(timeout: float = 3.0) -> bool:
    """Give keyboard focus to our bar. KWin scripts bypass focus-stealing prevention,
    which otherwise keeps our bar unfocused when it is opened from a raw evdev key listener."""
    r = run_script(BAR_JS + """
var ws=workspace.windowList(); var ok=false;
for (var i=0;i<ws.length;i++){ if(isBar(ws[i])){ if(ws[i].minimized) ws[i].minimized=false; workspace.activeWindow=ws[i]; ok=true; } }
reply(ok);
""", timeout)
    return bool(r)


def bar_active(timeout: float = 3.0) -> bool:
    return run_script(BAR_JS + "reply(isBar(workspace.activeWindow));", timeout) is True


def window_at(x: int, y: int):
    """The topmost visible window under a point, elo_combo's own bar excluded."""
    return run_script(_WIN_JS + BAR_JS + """
var ws=workspace.stackingOrder, best=null, d=workspace.currentDesktop;
for (var i=ws.length-1;i>=0 && !best;i--){ var w=ws[i], f=w.frameGeometry;
  if(w.minimized || w.hidden || w.deleted || isBar(w)) continue;
  if(!w.onAllDesktops && w.desktops && w.desktops.length && w.desktops.indexOf(d)<0) continue;
  if(%d>=f.x && %d<f.x+f.width && %d>=f.y && %d<f.y+f.height) best=w; }
reply(info(best));
""" % (x, x, y, y))
