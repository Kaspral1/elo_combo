<p align="center"><img src="images/banner.png" alt="elo_combo. Don't click. Just say it."></p>

# elo_combo

**Nicht klicken. Einfach sagen. Dein Computer macht, was du sagst.**

[English](../README.md) · [Polski](README.pl.md) · **Deutsch** · [Español](README.es.md) ·
[Français](README.fr.md) · [Português (Brasil)](README.pt-BR.md) · [简体中文](README.zh-CN.md) ·
[日本語](README.ja.md)

Sag deinem Linux-Desktop per Sprache oder Text, was zu tun ist, und ein KI-Modell erledigt es mit Maus, Tastatur und
Fenstern. Für KDE Plasma 6 unter Wayland. Funktioniert mit Claude, Codex oder einem lokalen Ollama-Modell. Die
Oberfläche gibt es auf Englisch und Polnisch.

<img src="images/bar-question.png" width="700" alt="Die Leiste während einer Aufgabe: elo_combo fragt, ob es Firefox verwenden darf">

<img src="images/bar-reply.png" width="700" alt="Die Leiste nach einer Aufgabe, mit der Antwort">

## So funktioniert es

1. **Du fragst.** Drücke `Ctrl+Alt+H` und tippe, oder tippe zweimal auf Ctrl und sprich.
2. **Die App schaut hin.** Sie listet die Schaltflächen, Felder und Texte des aktiven Fensters auf. Gibt das Fenster sie
   nicht preis, liest sie den Text aus einem Bild. Das Modell kann auch einen Screenshot anfordern.
3. **Das Modell antwortet mit kurzen Befehlen** wie `click #12` oder `type "hello"`. Sie laufen schon, während die
   Antwort noch eintrifft.
4. **Die App schaut erneut hin** und macht weiter, bis die Aufgabe erledigt ist. Du kannst die Anfrage jederzeit
   ergänzen, pausieren oder stoppen.

Eine Aufgabe kann auch in einem separaten, verborgenen Browser laufen, während du weiterarbeitest. Einfache Anfragen wie
"new tab" laufen ohne Modell.

**Bevor du es benutzt:**

- Die App fragt, bevor das Modell ein Programm sieht oder benutzt, und prüft das im Code. Du kannst ein Programm
  dauerhaft erlauben.
- Das Modell ist angewiesen, zu fragen, bevor es etwas sendet, kauft oder löscht. Der Code erzwingt das nicht, behalte
  also wichtige Aufgaben im Auge.
- Der Inhalt des Fensters und gegebenenfalls Screenshots gehen an den Anbieter des Modells: bei Claude an Anthropic, bei
  Codex an OpenAI. Mit Ollama bleiben sie auf deinem Computer.

## Voraussetzungen

KDE Plasma 6 unter Wayland, `python3-pyqt6`, `python3-gi`, `gir1.2-atspi-2.0`, `python3-evdev`, `ydotool` mit laufendem
`ydotoold` und Schreibzugriff auf `/dev/uinput`, `spectacle`, `wl-clipboard`, `qdbus6`, `busctl` und die angemeldete
Claude Code CLI (`claude`). Python 3.11 oder neuer.

Optional:

- `tesseract-ocr`, und `tesseract-ocr-pol` für Polnisch: Fenster ohne Bedienelemente
- `pw-record` (`pipewire-bin`) und [Handy](https://github.com/cjpais/Handy): Diktieren
- Brave, Chrome oder Chromium: der Hintergrundbrowser
- `bubblewrap`: die Skripte des Agenten
- `pdftotext` (`poppler-utils`): PDF-Dateien lesen
- Piper oder `spd-say`: Antworten vorlesen

## Installation

```sh
git clone https://github.com/Kaspral1/elo_combo.git
cd elo_combo
./install.sh
elo_combo          # startet die Tray-App
elo_combo toggle   # Leiste ein- oder ausblenden (auf Ctrl+Alt+H gelegt)
elo_combo history  # den Verlauf aller Aufgaben öffnen
elo_combo files    # den Ordner des Agenten öffnen
elo_combo notes    # das Notizfenster öffnen
elo_combo settings # Berechtigungen und Zeitplan
```

`install.sh` verlinkt `~/.local/bin/elo_combo`, legt einen Menüeintrag und einen Autostart-Eintrag an und aktiviert den
Benutzerdienst `ydotool`. Beim ersten Start stellt die App die virtuelle Maus von ydotoold auf ein flaches
Beschleunigungsprofil, damit relative Bewegungen 1:1 sind.

Die Einstellungen liegen in `~/.config/elo_combo/config.json` (`model`, `effort`, `max_steps`, `bar_pos`,
`custom_instructions`, `shortcut`, `language`).

### Sprache

Die App richtet sich nach der Sprache des Systems: Polnisch auf einem polnischen System, Englisch auf jedem anderen. Du
kannst die Sprache unter **⚙** > **Language** selbst wählen. Die Änderung wirkt, nachdem du die App neu gestartet hast.
Die einfachen Befehle weiter unten werden jederzeit in beiden Sprachen verstanden. Anfragen an das Modell können in
jeder Sprache sein, die es kennt. Das Diktieren hängt von den Sprachen deines Handy-Modells ab.

### Aktualisieren von hyperglide-linux

So hieß dieses Projekt früher. Klone dieses Repository erneut und führe `./install.sh` aus. Das Skript schließt die alte
App, überträgt ihre Einstellungen, Berechtigungen, den Verlauf und andere Daten sowie den Ordner des Agenten auf die
neuen Namen und entfernt den alten Befehl, die Menü- und Autostart-Einträge, die Tastenkürzel und den Aufnahmehelfer.
Existiert ein neuer Ordner bereits, bleibt der alte, wo er ist, und das Skript sagt es.

## Ohne Modell

Diese Befehle laufen auf dem Computer und verbrauchen keine Tokens. Sie funktionieren getippt oder diktiert. Das
[polnische README](README.pl.md) listet die polnischen auf.

| Sag | Was passiert |
| --- | --- |
| "new tab", "refresh", "go back" | Browser-Tastenkürzel, nur wenn ein Browser im Vordergrund ist |
| "scroll down", "again" | Scrollt das aktive Fenster; Wiederholung innerhalb von 30 s |
| "undo", "copy", "paste" | Ctrl+Z, C, V; in Terminals dem Modell überlassen |
| "open Dolphin", "open wikipedia.org" | Wechselt zu einer App mit genau diesem Namen oder startet sie; öffnet die Seite |
| "save note. Text" | Speichert eine Textnotiz |
| "save this", "save this with a note. Description" | Speichert einen Screenshot des Monitors unter dem Mauszeiger |
| "save selection", "save clipboard" | Speichert markierten oder kopierten Text oder ein Bild (nie Passwörter) |
| "show notes", "copy the last note" | Öffnet das Notizfenster; kopiert die neueste Notiz |
| "save macro NAME" | Speichert die zuletzt abgeschlossene Aufgabe |
| "NAME" oder "run macro NAME" | Spielt sie erneut ab |
| "show macros", "delete macro NAME" | Listet Makros auf; verschiebt eines nach `macros/usuniete` |
| "run macro NAME every day at 8:00" | Plant es ein; auch "on weekdays", "on Mondays and Wednesdays", "at 8 pm" |
| "stop running macro NAME", "show schedule" | Entfernt es aus dem Zeitplan; öffnet den Zeitplan |
| "revoke full access", "access settings" | Fragt wieder nach; öffnet die Einstellungen |

Alles andere geht an das Modell. Sofortaktionen schaltest du mit `"instant_commands": false` ab.

Ein Makro spielt seine aufgezeichneten Schritte ab und findet Schaltflächen anhand von Rolle und Name wieder. Punkte, die
per Koordinaten angeklickt wurden, werden nur in einem Fenster derselben App und Größe abgespielt. Lässt sich ein Schritt
nicht ausführen, führt das Modell die Aufgabe zu Ende. Endete die aufgezeichnete Aufgabe mit einer
Antwort, spielt das Makro keine Schritte ab: Das Modell führt die Aufgabe jedes Mal neu aus.
Bestätigungen werden bei jedem Durchlauf abgefragt. Makros enthalten den getippten Text, zeichne also keine Passwörter
auf.

Notizen und Makros sind einfache lokale Dateien in `~/.local/share/elo_combo/`.

## Einstellungen

Öffnen lassen sie sich über die Schaltfläche **⚙** in der Leiste, "Settings" im Tray-Menü, "elo_combo settings" (zur Leiste gesagt) oder den Befehl

`elo_combo settings`.

<img src="images/settings-general.png" width="600" alt="Einstellungen, der Tab General">

Der erste Tab enthält:

- **Language** (Sprache) der App.
- **Step limit** (Schrittlimit) für eine Aufgabe: 40, 80 (Standard), 150, 300 oder keines. Es wirkt sofort, auch während
  einer Aufgabe. Eine Aufgabe, die es erreicht, kann fortgesetzt werden. Warten zählt nicht. Bei jedem Limit endet eine
  Aufgabe nach 5 aufeinanderfolgenden Antworten, die sich nicht ausführen ließen.
- **Thinking** (`effort`) und **standing instructions** (dauerhafte Anweisungen) für das Modell, beides ab der nächsten
  Aufgabe.
- **Screenshots** für das Modell: bei Bedarf (Standard), immer oder nie, und ihre Größe: 800, 1120 (Standard) oder 1568
  Pixel. Mit "never" (nie) bekommt das Modell nur die Liste der Bedienelemente und Texte und kann daher Bilder oder
  Symbole nicht beurteilen.
- Sofortaktionen, Pausieren, wenn du die Maus benutzt, und Starten mit dem System.

**Commands** enthält deine eigenen Befehle: Ein kurzer steht für eine ganze Anfrage. **Voice and shortcuts** enthält
das Vorlesen der Antworten, wann sich das Mikrofon abschaltet, und die globalen Tastenkürzel. Berechtigungen und Zeitplan
haben eigene Tabs. Die übrigen Optionen stehen in `config.json`.

**Appearance** enthält die Deckkraft des Leistenhintergrunds (der Text bleibt voll sichtbar) und **Keep the bar above all windows**.
Ausgeschaltet ist die Leiste ein gewöhnliches Fenster: Andere Fenster können sie verdecken, und sie erscheint in der Fensterleiste. Sie
kommt nach vorn, wenn der Agent etwas fragt.

Änderungen warten, bis du auf **Apply** klickst; das Fenster weist darauf hin und zeigt, wann sie gespeichert sind. **Undo changes**
verwirft sie. Nur der Zeitplan wird sofort gespeichert.

### Vorlesen

Antworten werden auf diesem Computer vorgelesen, ohne Tokens und ohne Internet. Mit
[Piper](https://github.com/OHF-Voice/piper1-gpl) klingt die Stimme natürlich; ohne Piper wird `spd-say` des Systems
verwendet. Während eine Antwort vorgelesen wird, bringt **Silence** in der Leiste (oder `elo_combo quiet`) diese Antwort
zum Schweigen und die Aufgabe läuft weiter. **Read replies aloud** im Tray-Menü schaltet das Vorlesen dauerhaft ab.
elo_combo sucht hier nach Piper-Stimmen, `en_*` in der englischen App und `pl_*` in der polnischen:

```sh
python3 -m venv ~/.local/share/piper-tts/venv
~/.local/share/piper-tts/venv/bin/pip install piper-tts
mkdir -p ~/.local/share/piper-tts/voices   # en_US-*.onnx und en_US-*.onnx.json von huggingface.co/rhasspy/piper-voices
```

### Diktieren in der Claude-App

`Ctrl+Alt+M` funktioniert in jedem Fenster: Es holt das zuletzt benutzte Claude-Fenster nach vorn und drückt dessen eigene
Diktiertaste, Ctrl+D. Drücke es erneut, um das Diktat zu beenden. Eine Desktop-Aufgabe wartet, bis du die Nachricht mit
Enter sendest oder das Fenster verlässt.

## Die Leiste verschieben

Ziehe die Leiste an **⠿** oder an ihrem leeren Hintergrund. Klicke auf **⠿**, um eine von sechs Positionen zu wählen. Die
Position wird gemerkt (relativ zum Bildschirm); die Leiste öffnet sich dort auf dem Bildschirm mit dem Mauszeiger. Nahe am
unteren Rand wächst sie nach oben. Wenn der Agent unter der Leiste klicken muss, springt die Leiste trotzdem an den
anderen Rand.

## App-Berechtigungen

Bevor das Modell eine App sieht oder benutzt, fragt elo_combo: gar nicht, für diese Aufgabe oder immer. Das wird vor jedem
Blick und jeder Aktion im Code geprüft, egal was das Modell schreibt. Ändern kannst du es in den Einstellungen (Tray-Menü
oder `elo_combo settings`):

<img src="images/settings-access.png" width="600" alt="Einstellungen, der Tab App access">

- **Ask about every app** (bei jeder App fragen, Standard). Dauerhaft erlaubte Apps werden aufgelistet und können entfernt
  werden. Terminals werden abgelehnt, solange du nicht einschaltest, dass nach ihnen gefragt wird.
- **Full access** (Vollzugriff). Keine Fragen, Terminals eingeschlossen. Auch als Kontrollkästchen im Tray-Menü. Das
  Ausschalten wirkt sofort, auch während einer Aufgabe. Einschalten lässt er sich nur per Klick.

Du kannst Apps schon vor einer Aufgabe erlauben: Die Liste zeigt erst die Apps, nach denen der Agent schon gefragt hat,
dann die geöffneten, dann alle installierten. "Agent's permissions" im Tray-Menü oder "permissions" an die Leiste gesagt
öffnet sie.

Der Agent kann seine eigenen Berechtigungen nicht erweitern. Ein Klick auf ein Berechtigungselement wird ignoriert, wenn
er zusammen mit eigenen Eingaben des Agenten kommt, und Berechtigungen, die am Einstellungsfenster vorbei in
`config.json` geschrieben wurden, werden beim nächsten Start verworfen. Ein Terminal ist die Ausnahme: Damit kann der
Agent alles tun, was du kannst. KRunner zählt als Terminal.

Passwort- und Autorisierungsfenster (polkit, KWallet, pinentry) und die eigenen Fenster von elo_combo sind in beiden Modi
gesperrt. Dateiauswahldialoge und Abfragen zur Bildschirmfreigabe teilen sich ein Systemfenster, daher fragt elo_combo in
jeder Aufgabe danach. Sofortbefehle wie "paste" sind dein eigener Befehl und werden nicht abgefragt. Eine App mit
eingebautem Terminal (zum Beispiel eine IDE) zählt als normale App.

## Zeitplan

Geplante Makros laufen, während elo_combo läuft, nach einer Vorankündigung von 10 Sekunden (doppeltes Esc bricht ab). Ein
Lauf, der um mehr als 30 Minuten verpasst wurde, wird übersprungen. Desktop-Makros warten, bis der Bildschirm entsperrt
ist. Eine Frage, die 5 Minuten lang niemand beantwortet, zählt als "Nein". Der Zeitplan liegt in
`~/.config/elo_combo/schedule.json`.

## Hintergrundbrowser

Sag "in the background" vor einer Anfrage oder drücke **Background** in der Leiste, und die Aufgabe läuft in einem
separaten, verborgenen Browser (Brave, Chrome oder Chromium), während du den Computer weiter benutzt. Gleichzeitig kann
eine Desktop-Aufgabe laufen. Der Browser wird über eine private DevTools-Pipe gesteuert und hat ein eigenes Profil in
`~/.local/share/elo_combo/browser`, ist also anfangs nirgends angemeldet. Zum Anmelden wähle "Task browser: show and sign
in" im Tray-Menü, melde dich an und schließe das Fenster. Der Agent kann dort nicht in Passwortfelder tippen, keine
lokalen Dateien öffnen und nichts herunterladen. Der Browser schließt sich nach 10 Minuten ohne Aktivität.

## Tokens sparen

- **Warten kostet nichts.** `wait change` vergleicht einmal pro Sekunde kleine Bilder des Fensters, ohne das Modell, bis
  sich etwas geändert hat und wieder stillsteht. Ein blinkender Cursor wird ignoriert. Arbeitest du währenddessen in einem
  anderen Fenster, kehrt elo_combo nach Ablauf dieser Zeit zum Nachsehen zum Fenster der Aufgabe zurück.
  Auch ein einfaches `wait` ab 0,8 Sekunden endet früher, wenn sich das Fenster geändert hat und wieder stillsteht.
- **Du bestimmst das Tempo.** Der Regler "Check the screen every" in der Leiste ist die längste Wartezeit, bevor das Modell
  erneut hinschaut: 2 bis 120 Sekunden, standardmäßig 2. Er wirkt sofort, auch während einer Aufgabe, und auch per
  Sprache: "check every 20 seconds". Kurz ist schneller, verbraucht aber mehr Tokens; lang passt zu langsamer Arbeit wie
  dem Erzeugen von Bildern. Ändert sich der Bildschirm früher und kommt zur Ruhe, endet das Warten früher. "auto"
  überlässt die Zeit dem Modell. Makros behalten ihre eigenen Wartezeiten.
- **Das Modell kann von sich aus länger warten.** Wenn es etwas startet, das Minuten dauert (ein Video, ein Export, ein
  Upload), verwendet es `wait long 420` mit seiner eigenen Schätzung, bis zu einer Stunde, und der Regler verkürzt das
  nicht. Es schaut trotzdem früher hin, wenn sich der Bildschirm ändert und zur Ruhe kommt. Bewegst du den Regler während
  eines solchen Wartens, übernimmt er sofort.
- **Du kannst ein Warten beenden.** Während der Agent wartet, zeigt die Leiste **Ready now**. Klicke darauf (oder sag
  "ready"), wenn das Ergebnis da ist: Der Agent schaut sofort auf den Bildschirm und macht weiter.
- **Ein unveränderter Bildschirm wird nicht zweimal gesendet.** Ist der größte Teil der Liste gleich wie beim letzten
  Blick, bekommt das Modell nur, was neu, verschoben oder verschwunden ist. Jede sechste Liste wird wieder vollständig
  gesendet. Der Hintergrundbrowser sendet immer vollständige Listen.
- **Lange Unterhaltungen werden gekürzt.** Über 40.000 Tokens schreibt sich das Modell kurze Notizen, und die Aufgabe geht
  in einer neuen Unterhaltung mit diesen Notizen, der Liste der Schritte und dem aktuellen Bildschirm weiter. Die Schwelle
  änderst du mit `compact_tokens` in `config.json`.
- **Eine neue Anfrage beginnt frisch**, mit einem kurzen Protokoll der letzten drei Aufgaben. Eine Anfrage, die sich auf
  die vorherige bezieht ("now do the same...", "fix that"), behält die Unterhaltung für bis zu 50 Minuten.
- **Screenshots werden verkleinert** auf 1120 Pixel (960 im Hintergrundbrowser). Das Modell kann einen in voller Größe
  anfordern.

## Zu einer Aufgabe zurückkehren

Der Zustand einer Aufgabe wird nach jedem Schritt gespeichert, sodass sie durch Schließen der App, einen Absturz, einen
Neustart oder doppeltes Esc nicht verloren geht. Die Leiste zeigt dann "Unfinished task" mit **Resume** (fortsetzen) und
**Discard** (verwerfen); "resume" oder "continue the task" bewirkt dasselbe. Der Agent kehrt zu dem Fenster oder der Seite
zurück, in der er gearbeitet hat, prüft, was schon erledigt ist, und macht weiter. Auch die Protokolle der letzten drei
Aufgaben werden aufbewahrt, daher funktioniert "continue" auch nach einer beendeten Aufgabe.

Die Dateien liegen in `~/.local/share/elo_combo/tasks` (nur für dich lesbar) und werden nach 3 Tagen ignoriert. "New
conversation" im Tray-Menü löscht sie.

## Verlauf

"History" im Tray-Menü, "show history", **All conversations** im Verlauf der Leiste oder `elo_combo history` öffnet alle
früheren Aufgaben: was du gefragt hast, die Antworten, Fragen und auf Wunsch die Schritte. Du kannst suchen, kopieren und
einzelne Einträge in den Papierkorb verschieben. "New conversation" löscht den Verlauf nicht.

Auch der Agent kann dort nachsehen: Er verwendet `history "words"`, wenn du dich auf etwas von früher beziehst. Nur die
passenden Teile werden an das Modell gesendet. Die Dateien liegen in `~/.local/share/elo_combo/history`, nur für dich
lesbar. Sie enthalten den Text, den der Agent getippt hat.

## Der Ordner des Agenten

Der Agent bewahrt Dateien in `elo_combo` in deinem Dokumentenordner auf (zum Beispiel `~/Documents/elo_combo`; ändern
kannst du das mit `files_dir`). Ist dieser Ordner ein Checkout dieses Projekts, wird stattdessen `elo_combo-files`
verwendet. Öffne ihn mit "Agent's files" im Tray-Menü, "show the agent's files" oder `elo_combo files`.

Die Ordnernamen sind in beiden Sprachen der App polnisch.

| Ordner | Was der Agent dort ablegt |
| --- | --- |
| `dla-agenta` (für den Agenten) | nichts: dieser Ordner ist für deine Dateien |
| `dokumenty` (Dokumente) | fertige Ergebnisse für dich: Recherchen, Vergleiche, längere Texte |
| `zadania` (Aufgaben) | Arbeitsdaten längerer Aufgaben, je ein Unterordner |
| `skrypty` (Skripte) | Skripte, die er wiederverwenden kann |
| `wiedza` (Wissen) | kurze Lektionen über Websites und Apps |

- **Dateien von dir.** Lege sie in `dla-agenta` ab und sag zum Beispiel "I gave you a file, summarize it" (ich habe dir
  eine Datei gegeben, fasse sie zusammen). Der Agent bekommt mit jeder Anfrage die Liste seiner Dateien (auch mit einer, die während einer Aufgabe dazukommt) und liest sie nur. Er versteht Text, PDF (`pdftotext`), Word, Excel, PowerPoint,
  OpenDocument und Bilder. Kopiere Dateien dorthin: Verknüpfungen wird nicht gefolgt.
- **Weniger Tokens.** Daten gehen portionsweise in eine Datei, statt in der Unterhaltung zu bleiben. Der Agent durchsucht
  Dateien nach den Zeilen, die er braucht, und ein Skript kann eine lange Liste zählen oder sortieren, ohne dass das Modell
  sie liest. Im Hintergrundbrowser kann er den Text einer ganzen Seite speichern, ohne ihn zu lesen. Beim Lesen einer Datei
  wird der Bildschirm nicht erneut gesendet.
- **Er lernt dazu.** Lektionen, deren Dateiname zur Anfrage, zum Fenster oder zur Seite passt, werden dem Modell zu Beginn
  einer Aufgabe mitgegeben, höchstens 3000 Zeichen. Du kannst sie bearbeiten oder löschen.
- **Grenzen.** Der Agent kann nur Pfade innerhalb dieses Ordners angeben und nichts löschen. Ältere Versionen von Dateien,
  die er ersetzt, werden in `.wersje` aufbewahrt; lösche sie selbst, wenn sie Platz belegen. Inhalte, die er liest, gehen
  an das Modell.
- **Skripte** (`.py`, `.sh`) laufen ohne Nachfrage, aber in einer Sandbox (`bubblewrap`): dieser Ordner nur lesbar, kein
  Netzwerk, keine deiner anderen Dateien, höchstens 60 Sekunden. Ohne `bubblewrap` laufen sie nicht.

## Pausieren und die Maus teilen

- **Pause** in der Leiste, `Ctrl+Alt+P`, "pause" oder `elo_combo pause` hält die Aufgabe vor ihrem nächsten Schritt an.
  **Continue** (oder "continue") macht an derselben Stelle weiter: Der Modellprozess und seine Unterhaltung bleiben offen.
- **Auch Diktieren hält die Aufgabe an**, vom doppelten Ctrl bis dein Text transkribiert ist. Der Agent bekommt den Text vor
  seinem nächsten Schritt und verwirft die Schritte, die er ohne ihn geplant hatte. Esc oder eine Aufnahme ohne Sprache
  lässt ihn weitermachen. Hat sich das Mikrofon von selbst abgeschaltet, wartet die Aufgabe, bis du Enter oder
  **Continue** drückst.
- **Wenn du die Maus bewegst, das Touchpad benutzt oder tippst**, wartet eine Desktop-Aufgabe, bis du sie 3 Sekunden lang
  (`quiet_s`) in Ruhe gelassen hast, holt dann ihr Fenster zurück und macht weiter. Das Tray-Menü schaltet das ab. Die
  eigenen Eingaben des Agenten werden daran erkannt, dass sie vom virtuellen Gerät von ydotool kommen. Aufgaben im
  Hintergrundbrowser warten nicht.
- **Währenddessen denkt er weiter.** Er schaut sich das Fenster der Aufgabe an und plant den nächsten Schritt, damit der
  Schritt bereit ist, wenn du aufhörst. Das funktioniert auch, während du ein anderes Fenster benutzt, außer das Fenster
  der Aufgabe ist minimiert.
- **Bilder eines verdeckten Fensters** brauchen eine KWin-Berechtigung. `install.sh` erteilt sie einer separaten Kopie des
  Python-Interpreters, `~/.local/share/elo_combo/bin/elo_combo-capture`. elo_combo nutzt sie nur für das Fenster der
  Aufgabe und nur, wenn du diese App erlaubt hast, aber jedes Programm, das unter deinem Benutzer läuft, könnte diese Kopie
  ebenfalls starten. Um das abzuschalten, entferne die Kopie: Der Agent wartet dann, bis das Fenster der Aufgabe im
  Vordergrund ist.
- Sieht das Fenster der Aufgabe noch so aus wie vorher, wird der geplante Schritt ausgeführt. Hast du gescrollt oder etwas
  geändert, bekommt das Modell zuerst einen neuen Blick auf den Bildschirm, in derselben Unterhaltung. Ein bereits
  laufender Schritt wird nicht mittendrin abgebrochen.

## Wenn etwas kaputtgeht

Bedienelemente werden über AT-SPI in einem separaten Hilfsprozess (`a11y.py`) gelesen. Stürzt er ab oder ist der
Accessibility-Bus weg, läuft die App weiter und liest das Fenster per OCR; beim nächsten Blick startet ein neuer
Hilfsprozess. Ein Absturz der App selbst schreibt einen Stacktrace nach stderr, und die Aufgabe kann fortgesetzt werden.
Um ein Log zu führen, starte die App mit `elo_combo 2>> ~/.local/state/elo_combo.log`. Das Log enthält Teile deiner
Anfragen und des Bildschirms.

## Eine Aufgabe stoppen

Drücke in einem beliebigen Fenster zweimal innerhalb einer Sekunde Esc (`"double_esc": false` schaltet das ab), klicke auf
Stop oder führe `elo_combo stop` aus. Dies und das doppelte Ctrl lesen die Tastatur über evdev, daher muss der Benutzer in
der Gruppe `input` sein.

## Modelle

Neben Claude listet das Modellmenü Codex-Modelle (benötigt die mit ChatGPT angemeldete `codex` CLI) und in einem lokalen
Ollama installierte Modelle auf. Codex läuft über `codex app-server` mit abgeschalteten Tools; der Inhalt des Fensters und
Screenshots gehen an OpenAI. Mit Ollama verlässt nichts den Computer.

Das Menü zeigt alle Claude-Modelle, die dein Konto in der `claude` CLI anbietet, ältere in einem Untermenü. Lange Namen werden in
der Leiste gekürzt; den ganzen Namen siehst du, wenn du mit der Maus darauf zeigst.

## Fenster ohne Bedienelemente

Firefox listet alles auf, was der Agent ohne Screenshot braucht: Bedienelemente, Felder, Bilder und den Text des
sichtbaren Teils der Seite. Er ist der bessere Browser für Desktop-Aufgaben; Chromium-basierte Browser werden aus einem
Bild gelesen.

Chromium-basierte Apps (Brave, Chrome, Electron) geben über AT-SPI keine Bedienelemente preis, sofern sie nicht mit
`--force-renderer-accessibility` gestartet werden. Listet ein Fenster weniger als 8 Bedienelemente auf, wird sein Text mit
Tesseract gelesen, in der Sprache der App, wenn deren Daten installiert sind, und als anklickbare Elemente angeboten. Das
dauert etwa 1 s pro Blick und übersieht Symbole und leere Felder, für die das Modell einen Screenshot anfordert.
`"ocr": false` schaltet es ab.

## Tokenverbrauch

Die Leiste zeigt die Tokens, die die aktuelle Aufgabe und der heutige Tag verbraucht haben (neuer Input + Output,
Cache-Lesezugriffe separat). Fahre mit der Maus darüber, um eine Aufschlüsselung pro Modell und eine Schätzung nach den
API-Listenpreisen zu sehen. Die Tagessummen werden in `~/.local/state/elo_combo-usage.json` gespeichert.

Die zwei Ringe in der Leiste zeigen, wie viel deines Claude- oder Codex-Plans verbraucht ist: der äußere für das 5-Stunden-Limit,
der innere für die Woche. Ab 75 % werden sie gelb, ab 90 % rot. Zeige mit der Maus darauf, um zu sehen, wann die Limits zurückgesetzt
werden; ein Klick aktualisiert sie. Die Zahlen kommen aus den CLIs `claude` und `codex` und verbrauchen keine Tokens. Mit einem
API-Schlüssel oder einem lokalen Modell gibt es keine Ringe.

## Mitwirken

Führe nach dem Klonen einmal `git config core.hooksPath .githooks` aus. Commits, die Schlüssel, Passwörter, deine globale
Git-E-Mail-Adresse oder Pfade zu deinem Home-Verzeichnis enthalten, werden dann gestoppt. Unter `.githooks/check.py`
findest du die Details und wie du eigene private Wörter hinzufügst.

## Im Vergleich zum macOS-Original

Dies ist eine Neuimplementierung der Idee hinter [Hyperglide](https://github.com/Szewowsky/Hyperglide), einer macOS-App in
Swift, in Python. Die Aktionssprache und die Art, wie Claude Code verwendet wird, wurden beibehalten. Die Teile, die es nur
unter macOS gibt, wurden ersetzt:

| Hyperglide für macOS | elo_combo |
| --- | --- |
| AppKit/SwiftUI-Befehlsleiste | Rahmenlose PyQt6-Leiste, von einem KWin-Skript platziert und im Vordergrund gehalten |
| Accessibility API (Bedienelemente lesen) | AT-SPI (`gi.repository.Atspi`) |
| Klicken und Tippen per CGEvent | Zuerst AT-SPI-Aktionen, dann `ydotool` (uinput); Nicht-ASCII-Text über `wl-copy` + Einfügen |
| Fensterliste, Fokus, Zeigerposition | Einmalige KWin-Skripte, die über D-Bus zurückmelden |
| ScreenCaptureKit | `spectacle` (aktives Fenster, ohne Dekorationen), ScreenShot2 von KWin für ein verdecktes Fenster |
| `claude -p --input-format stream-json` | Dieselben Flags, Befehle laufen, während die Antwort gestreamt wird |
| Globaler Hotkey | KGlobalAccel über D-Bus, Standard `Ctrl+Alt+H` |
| Sprache (Parakeet, Apple Speech) | Zweimal Ctrl tippen: nimmt das Mikrofon mit `pw-record` auf, transkribiert mit `handy --transcribe-file` (lokales Modell von Handy), sendet den Text. Einmal Ctrl tippen zum Beenden, Esc bricht ab. Das Mikrofon schaltet sich nach 2 Minuten Stille (`dictation_silence_s`) oder nach insgesamt 10 Minuten (`dictation_max_s`) von selbst ab; der Text wartet dann in der Leiste auf Enter |

Nicht portiert: Zeichnungen auf dem Bildschirm (`arrow`, `box`, ... werden zu Text), die modellunabhängige Prüfung von
Send- und Delete-Schaltflächen, die fortlaufende Unterhaltung, OpenCode und Anbieter mit API-Schlüssel.

## Lizenz

MIT, siehe [LICENSE](../LICENSE). Basiert auf [Hyperglide](https://github.com/Szewowsky/Hyperglide) für macOS, das auf
[Glide](https://github.com/kendrekaran/glide) basiert. Beide stehen unter der MIT-Lizenz.
