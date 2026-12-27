<p align="center"><img src="images/banner.png" alt="elo_combo. Don't click. Just say it."></p>

# elo_combo

**Ne cliquez plus. Dites-le. Votre ordinateur fait ce que vous dites.**

[English](../README.md) · [Polski](README.pl.md) · [Deutsch](README.de.md) · [Español](README.es.md) ·
**Français** · [Português (Brasil)](README.pt-BR.md) · [简体中文](README.zh-CN.md) ·
[日本語](README.ja.md)

Dites à votre bureau Linux quoi faire, à la voix ou par écrit, et un modèle d'IA le fait avec votre souris, votre
clavier et vos fenêtres. Pour KDE Plasma 6 sous Wayland. Fonctionne avec Claude, Codex ou un modèle Ollama local.
L'interface existe en anglais et en polonais.

<img src="images/bar-question.png" width="700" alt="La barre pendant une tâche : elo_combo demande s'il peut utiliser Firefox">

<img src="images/bar-reply.png" width="700" alt="La barre après une tâche, avec la réponse">

## Comment ça marche

1. **Vous demandez.** Appuyez sur `Ctrl+Alt+H` et écrivez, ou appuyez deux fois sur Ctrl et parlez.
2. **Il regarde.** L'application dresse la liste des boutons, des champs et du texte de la fenêtre active. Si la fenêtre
   ne les expose pas, elle lit le texte à partir d'une image. Le modèle peut aussi demander une capture d'écran.
3. **Le modèle répond par des commandes courtes**, comme `click #12` ou `type "hello"`. Elles s'exécutent pendant que
   la réponse est encore en train d'arriver.
4. **Il regarde à nouveau** et continue jusqu'à ce que la tâche soit terminée. Vous pouvez à tout moment compléter la
   demande, la mettre en pause ou l'arrêter.

Une tâche peut aussi s'exécuter dans un navigateur séparé et masqué pendant que vous continuez à travailler. Les
demandes simples, comme "new tab" (nouvel onglet), s'exécutent sans modèle.

**Avant de l'utiliser :**

- L'application demande votre accord avant que le modèle voie ou utilise un programme, et le vérifie dans le code. Vous
  pouvez autoriser un programme définitivement.
- Le modèle a pour consigne de demander avant d'envoyer, d'acheter ou de supprimer quoi que ce soit. Le code ne
  l'impose pas : surveillez donc les tâches importantes.
- Le contenu de la fenêtre, et les captures d'écran quand elles sont utilisées, sont envoyés au fournisseur du modèle :
  Anthropic pour Claude, OpenAI pour Codex. Avec Ollama, ils restent sur votre ordinateur.

## Prérequis

KDE Plasma 6 sous Wayland, `python3-pyqt6`, `python3-gi`, `gir1.2-atspi-2.0`, `python3-evdev`, `ydotool` avec `ydotoold`
en cours d'exécution et un accès en écriture à `/dev/uinput`, `spectacle`, `wl-clipboard`, `qdbus6`, `busctl`, et la CLI
Claude Code (`claude`) avec une session ouverte. Python 3.11 ou plus récent.

Facultatif :

- `tesseract-ocr`, et `tesseract-ocr-pol` pour le polonais : fenêtres sans contrôles
- `pw-record` (`pipewire-bin`) et [Handy](https://github.com/cjpais/Handy) : dictée
- Brave, Chrome ou Chromium : le navigateur en arrière-plan
- `bubblewrap` : les scripts de l'agent
- `pdftotext` (`poppler-utils`) : lecture des fichiers PDF
- Piper ou `spd-say` : lecture des réponses à voix haute

## Installation

```sh
git clone https://github.com/Kaspral1/elo_combo.git
cd elo_combo
./install.sh
elo_combo          # démarre l'application dans la zone de notification
elo_combo toggle   # affiche ou masque la barre (associé à Ctrl+Alt+H)
elo_combo history  # ouvre l'historique de toutes les tâches
elo_combo files    # ouvre le dossier de l'agent
elo_combo notes    # ouvre la fenêtre des notes
elo_combo settings # autorisations et planification
```

`install.sh` crée le lien `~/.local/bin/elo_combo`, ajoute une entrée de menu et une entrée de démarrage automatique,
et active le service utilisateur `ydotool`. Au premier lancement, l'application règle la souris virtuelle de ydotoold
sur un profil d'accélération plat, pour que les déplacements relatifs soient en 1:1.

Les réglages se trouvent dans `~/.config/elo_combo/config.json` (`model`, `effort`, `max_steps`, `bar_pos`,
`custom_instructions`, `shortcut`, `language`).

### Langue

L'application suit la langue du système : polonais sur un système en polonais, anglais sur tous les autres. Vous pouvez
en choisir une vous-même sous **⚙** > **Language** ; le changement prend effet après un redémarrage de l'application.
Les phrases simples ci-dessous sont comprises à tout moment dans les deux langues. Les demandes au modèle peuvent être
formulées dans n'importe quelle langue qu'il connaît. La dictée dépend des langues de votre modèle Handy.

### Mise à jour depuis hyperglide-linux

C'était l'ancien nom de ce projet. Clonez à nouveau ce dépôt et lancez `./install.sh`. Il ferme l'ancienne application,
déplace ses réglages, autorisations, historique et autres données ainsi que le dossier de l'agent vers les nouveaux
noms, et supprime l'ancienne commande, les entrées de menu et de démarrage automatique, les raccourcis et l'outil de
capture. Si un nouveau dossier existe déjà, l'ancien est laissé à sa place et le script le signale.

## Sans modèle

Ces commandes s'exécutent sur l'ordinateur et ne consomment aucun token. Les phrases fonctionnent écrites ou dictées.
Le [README en polonais](README.pl.md) donne la liste des phrases polonaises.

| Dites | Ce qui se passe |
| --- | --- |
| "new tab", "refresh", "go back" | Raccourcis du navigateur, seulement quand un navigateur est au premier plan |
| "scroll down", "again" | Fait défiler la fenêtre active ; répétez dans les 30 s |
| "undo", "copy", "paste" | Ctrl+Z, C, V ; laissé au modèle dans les terminaux |
| "open Dolphin", "open wikipedia.org" | Bascule vers une application portant exactement ce nom ou la lance ; ouvre la page |
| "save note. Text" | Enregistre une note textuelle |
| "save this", "save this with a note. Description" | Enregistre une capture de l'écran situé sous le pointeur |
| "save selection", "save clipboard" | Enregistre le texte ou l'image sélectionnés ou copiés (jamais les mots de passe) |
| "show notes", "copy the last note" | Ouvre la fenêtre des notes ; copie la note la plus récente |
| "save macro NAME" | Enregistre la dernière tâche terminée |
| "NAME" ou "run macro NAME" | La rejoue |
| "show macros", "delete macro NAME" | Liste les macros ; en déplace une vers `macros/usuniete` |
| "run macro NAME every day at 8:00" | La planifie ; aussi "on weekdays", "on Mondays and Wednesdays", "at 8 pm" |
| "stop running macro NAME", "show schedule" | La retire de la planification ; ouvre la planification |
| "revoke full access", "access settings" | Revient aux demandes d'autorisation ; ouvre les réglages |

Tout le reste est envoyé au modèle. Désactivez les actions instantanées avec `"instant_commands": false`.

Une macro rejoue ses étapes enregistrées et retrouve les boutons par leur rôle et leur nom. Les points cliqués par
coordonnées ne sont rejoués que dans une fenêtre de la même application et de la même taille. Si une étape ne peut pas
s'exécuter, le modèle termine la tâche. Si la tâche enregistrée s'est terminée par une réponse,
la macro ne rejoue pas les étapes : le modèle refait la tâche à chaque fois. Les
confirmations sont demandées à chaque exécution. Les macros conservent le texte qui a été saisi : n'enregistrez donc
pas de mots de passe.

Les notes et les macros sont de simples fichiers locaux dans `~/.local/share/elo_combo/`.

## Réglages

Ils s'ouvrent avec le bouton **⚙** de la barre, "Settings" dans le menu de la zone de notification, "elo_combo settings" dit à la barre,
ou la commande `elo_combo settings`.

<img src="images/settings-general.png" width="600" alt="Réglages, onglet General">

Le premier onglet contient :

- **Language** (la langue) de l'application.
- **Step limit** (limite d'étapes) pour une tâche : 40, 80 (par défaut), 150, 300 ou aucune. Elle prend effet
  immédiatement, même pendant une tâche. Une tâche qui l'atteint peut être reprise. L'attente ne compte pas. Quelle que
  soit la limite, une tâche se termine après 5 réponses d'affilée impossibles à exécuter.
- **Thinking** (réflexion, `effort`) et **standing instructions** (consignes permanentes) pour le modèle, les deux à
  partir de la tâche suivante.
- **Screenshots** (captures d'écran) pour le modèle : au besoin (par défaut), toujours ou jamais, et leur taille : 800,
  1120 (par défaut) ou 1568 pixels. Avec "never" (jamais), le modèle ne reçoit que la liste des contrôles et le texte :
  il ne peut donc pas juger les images ni les icônes.
- Les actions instantanées, la mise en pause quand vous utilisez la souris et le lancement au démarrage du système.

**Commands** (commandes) contient vos propres phrases : une phrase courte remplace une demande entière. **Voice and
shortcuts** (voix et raccourcis) regroupe la lecture des réponses à voix haute, le moment où le micro se coupe et les
raccourcis globaux. Les autorisations et la planification ont leurs propres onglets. Les autres options se trouvent
dans `config.json`.

**Appearance** contient l'opacité du fond de la barre (le texte reste entièrement visible) et **Keep the bar above all windows**.
Désactivée, la barre est une fenêtre ordinaire : d'autres peuvent la couvrir et elle figure dans la barre des tâches. Elle passe au
premier plan quand l'agent pose une question.

Les modifications attendent que vous cliquiez sur **Apply** ; la fenêtre le signale et indique quand elles sont enregistrées. **Undo
changes** les annule. Seule la planification est enregistrée aussitôt.

### Lecture à voix haute

Les réponses sont lues sur cet ordinateur, sans tokens ni internet. Avec
[Piper](https://github.com/OHF-Voice/piper1-gpl), la voix est naturelle ; sans lui, le `spd-say` du système est utilisé.
Pendant la lecture d'une réponse, **Silence** sur la barre (ou `elo_combo quiet`) fait taire cette réponse et la tâche
continue. **Read replies aloud** (lire les réponses à voix haute) dans le menu de la zone de notification désactive la
lecture pour de bon. elo_combo cherche les voix Piper ici, `en_*` pour l'application en anglais et `pl_*` pour celle en
polonais :

```sh
python3 -m venv ~/.local/share/piper-tts/venv
~/.local/share/piper-tts/venv/bin/pip install piper-tts
mkdir -p ~/.local/share/piper-tts/voices   # en_US-*.onnx et en_US-*.onnx.json depuis huggingface.co/rhasspy/piper-voices
```

### Dicter dans l'application Claude

`Ctrl+Alt+M` fonctionne dans n'importe quelle fenêtre : il ramène au premier plan la dernière fenêtre Claude utilisée et
appuie sur sa propre touche de dictée, Ctrl+D. Appuyez à nouveau pour terminer la dictée. Une tâche sur le bureau attend
que vous envoyiez le message avec Entrée ou que vous quittiez cette fenêtre.

## Déplacer la barre

Faites glisser la barre par **⠿** ou par son fond vide. Cliquez sur **⠿** pour choisir l'un des six emplacements.
L'emplacement est mémorisé (par rapport à l'écran) ; la barre s'y ouvre, sur l'écran où se trouve le pointeur. Près du
bord inférieur, elle s'agrandit vers le haut. Quand l'agent doit cliquer sous la barre, celle-ci saute quand même vers
le bord opposé.

## Autorisations des applications

Avant que le modèle voie ou utilise une application, elo_combo demande : pas du tout, pour cette tâche, ou toujours.
C'est vérifié dans le code avant chaque regard et chaque action, quoi que le modèle écrive. Vous pouvez le modifier dans
les réglages (menu de la zone de notification ou `elo_combo settings`) :

<img src="images/settings-access.png" width="600" alt="Réglages, onglet App access">

- **Ask about every app** (demander pour chaque application, par défaut). Les applications autorisées définitivement
  sont listées et peuvent être retirées. Les terminaux sont refusés tant que vous n'activez pas la demande pour eux.
- **Full access** (accès complet). Aucune question, terminaux compris. Existe aussi en case à cocher dans le menu de la
  zone de notification. Sa désactivation prend effet immédiatement, même pendant une tâche. Il ne peut être activé que
  par un clic.

Vous pouvez autoriser des applications avant une tâche : la liste contient les applications pour lesquelles l'agent a
déjà demandé, puis celles qui sont ouvertes, puis toutes les applications installées. "Agent's permissions"
(autorisations de l'agent) dans le menu de la zone de notification, ou "permissions" dit à la barre, l'ouvre.

L'agent ne peut pas élargir ses propres autorisations. Un clic sur un contrôle d'autorisation est ignoré quand il
survient en même temps qu'une saisie de l'agent, et les autorisations écrites dans `config.json` sans passer par la
fenêtre des réglages sont supprimées au démarrage suivant. Le terminal est une exception : avec un terminal, l'agent
peut faire tout ce que vous pouvez faire. KRunner compte comme un terminal.

Les fenêtres de mot de passe et d'autorisation (polkit, KWallet, pinentry) et les propres fenêtres d'elo_combo sont
bloquées dans les deux modes. Les sélecteurs de fichiers et les demandes de partage d'écran partagent une même fenêtre
système : elo_combo demande donc l'autorisation pour elle à chaque tâche. Les phrases instantanées comme "paste" sont
vos propres ordres et ne font l'objet d'aucune demande. Une application avec un terminal intégré (un IDE, par exemple)
compte comme une application normale.

## Planification

Les macros planifiées s'exécutent tant qu'elo_combo tourne, après un préavis de 10 secondes (un double Esc annule).
Une exécution manquée de plus de 30 minutes est sautée. Les macros du bureau attendent que l'écran soit déverrouillé.
Une question restée sans réponse pendant 5 minutes compte comme un "non". La planification se trouve dans
`~/.config/elo_combo/schedule.json`.

## Navigateur en arrière-plan

Dites "in the background" (en arrière-plan) avant une demande, ou appuyez sur **Background** dans la barre, et la tâche
s'exécute dans un navigateur séparé et masqué (Brave, Chrome ou Chromium) pendant que vous continuez à utiliser
l'ordinateur. Une tâche sur le bureau peut s'exécuter en même temps. Le navigateur est piloté par un canal DevTools
privé et possède son propre profil dans `~/.local/share/elo_combo/browser` : au départ, il n'est donc connecté à aucun
compte. Pour vous connecter, choisissez "Task browser: show and sign in" dans le menu de la zone de notification,
connectez-vous, puis fermez la fenêtre. L'agent ne peut pas y saisir de texte dans les champs de mot de passe, ouvrir
des fichiers locaux ni télécharger. Il se ferme après 10 minutes d'inactivité.

## Économiser des tokens

- **Attendre ne coûte rien.** `wait change` compare de petites images de la fenêtre une fois par seconde, sans le
  modèle, jusqu'à ce que quelque chose ait changé puis se soit stabilisé. Un curseur clignotant est ignoré. Si vous
  travaillez entre-temps dans une autre fenêtre, elo_combo revient à la fenêtre de la tâche pour regarder une fois ce
  délai écoulé.
  Un simple `wait` d'au moins 0,8 seconde se termine aussi plus tôt si la fenêtre a changé puis s'est stabilisée.
- **C'est vous qui fixez le rythme.** Le curseur "Check the screen every" (vérifier l'écran toutes les) de la barre
  correspond à l'attente maximale avant que le modèle regarde à nouveau : de 2 à 120 secondes, 2 par défaut. Il prend
  effet immédiatement, même pendant une tâche, et aussi à la voix : "check every 20 seconds". Une valeur courte est plus
  rapide mais consomme plus de tokens ; une valeur longue convient aux travaux lents comme la génération d'images. Si
  l'écran change et se stabilise plus tôt, l'attente se termine plus tôt. "auto" laisse le modèle décider de la durée.
  Les macros conservent leurs propres attentes.
- **Le modèle peut attendre plus longtemps de lui-même.** Quand il lance une opération qui prend des minutes (une vidéo,
  un export, un envoi de fichier), il utilise `wait long 420` avec sa propre estimation, jusqu'à une heure, et le
  curseur ne l'écourte pas. Il regarde tout de même plus tôt si l'écran change et se stabilise. Déplacer le curseur
  pendant une telle attente reprend la main immédiatement.
- **Vous pouvez mettre fin à une attente.** Pendant que l'agent attend, la barre affiche **Ready now** (prêt
  maintenant). Cliquez dessus (ou dites "ready") quand le résultat est là : l'agent regarde aussitôt l'écran et
  continue.
- **Un écran inchangé n'est pas envoyé deux fois.** Quand la liste est en grande partie la même que lors du dernier
  regard, le modèle ne reçoit que ce qui est nouveau, déplacé ou disparu. Une liste sur six est renvoyée en entier. Le
  navigateur en arrière-plan envoie toujours les listes entières.
- **Les longues conversations sont raccourcies.** Au-delà de 40 000 tokens, le modèle se rédige de courtes notes, et la
  tâche se poursuit dans une nouvelle conversation avec ces notes, la liste des étapes et l'écran actuel. Modifiez le
  seuil avec `compact_tokens` dans `config.json`.
- **Une nouvelle demande repart de zéro**, avec un bref résumé des trois dernières tâches. Une demande qui fait
  référence à la précédente ("now do the same...", "fix that") conserve la conversation jusqu'à 50 minutes.
- **Les captures d'écran sont réduites** à 1120 pixels (960 dans le navigateur en arrière-plan). Le modèle peut en
  demander une en taille réelle.

## Reprendre une tâche

L'état d'une tâche est enregistré après chaque étape : fermer l'application, un plantage, un redémarrage ou un double
Esc ne la font donc pas perdre. La barre affiche alors "Unfinished task" (tâche inachevée) avec **Resume** (reprendre)
et **Discard** (abandonner) ; "resume" ou "continue the task" fait la même chose. L'agent revient à la fenêtre ou à la
page dans laquelle il travaillait, vérifie ce qui est déjà fait et continue. Les résumés des trois dernières tâches sont
aussi conservés : "continue" fonctionne donc également après une tâche terminée.

Les fichiers se trouvent dans `~/.local/share/elo_combo/tasks` (lisibles par vous seul) et sont ignorés après 3 jours.
"New conversation" (nouvelle conversation) dans le menu de la zone de notification les efface.

## Historique

"History" dans le menu de la zone de notification, "show history", **All conversations** (toutes les conversations) dans
l'historique de la barre ou `elo_combo history` ouvre toutes les tâches passées : ce que vous avez demandé, les
réponses, les questions et, sur demande, les étapes. Vous pouvez chercher, copier et mettre des entrées une par une à la
corbeille. "New conversation" ne l'efface pas.

L'agent peut aussi y regarder : il utilise `history "words"` quand vous faites référence à quelque chose d'antérieur.
Seuls les passages correspondants sont envoyés au modèle. Les fichiers se trouvent dans
`~/.local/share/elo_combo/history`, lisibles par vous seul. Ils contiennent le texte que l'agent a saisi.

## Le dossier de l'agent

L'agent conserve des fichiers dans `elo_combo`, dans votre dossier de documents (par exemple `~/Documents/elo_combo` ;
modifiable avec `files_dir`). Si ce dossier est une copie de travail de ce projet, `elo_combo-files` est utilisé à la
place. Ouvrez-le avec "Agent's files" (fichiers de l'agent) dans le menu de la zone de notification,
"show the agent's files" ou `elo_combo files`.

Les noms des dossiers sont en polonais dans les deux langues de l'application.

| Dossier | Ce que l'agent y met |
| --- | --- |
| `dla-agenta` (pour l'agent) | rien : celui-ci est réservé à vos fichiers |
| `dokumenty` (documents) | les résultats finis pour vous : recherches, comparatifs, textes longs |
| `zadania` (tâches) | les données de travail des tâches longues, un sous-dossier par tâche |
| `skrypty` (scripts) | des scripts qu'il peut réutiliser |
| `wiedza` (connaissances) | de courtes leçons sur des sites et des applications |

- **Vos fichiers.** Déposez-les dans `dla-agenta` et dites, par exemple, "I gave you a file, summarize it" (je t'ai donné
  un fichier, résume-le). L'agent reçoit la liste de ses fichiers avec chaque demande (y compris une demande ajoutée
  pendant une tâche) et se contente de les lire. Il comprend le texte, les PDF (`pdftotext`), Word, Excel, PowerPoint,
  OpenDocument et les images. Copiez les fichiers dans ce dossier : les liens ne sont pas suivis.
- **Moins de tokens.** Les données sont écrites par lots dans un fichier au lieu de rester dans la conversation. L'agent
  cherche dans les fichiers les lignes dont il a besoin, et un script peut compter ou trier une longue liste sans que le
  modèle la lise. Dans le navigateur en arrière-plan, il peut enregistrer le texte d'une page entière sans le lire. Lire
  un fichier ne renvoie pas l'écran.
- **Il apprend.** Les leçons dont le nom de fichier correspond à la demande, à la fenêtre ou à la page sont transmises au
  modèle au début d'une tâche, à hauteur de 3000 caractères au maximum. Vous pouvez les modifier ou les supprimer.
- **Limites.** L'agent ne peut désigner que des chemins à l'intérieur de ce dossier et ne peut rien supprimer. Les
  anciennes versions des fichiers qu'il remplace sont conservées dans `.wersje` ; supprimez-les vous-même si elles
  prennent de la place. Les contenus qu'il lit sont envoyés au modèle.
- **Les scripts** (`.py`, `.sh`) s'exécutent sans demander, mais dans un bac à sable (`bubblewrap`) : ce dossier en
  lecture seule, pas de réseau, aucun autre de vos fichiers, 60 secondes au maximum. Sans `bubblewrap`, ils ne
  s'exécutent pas.

## Mettre en pause et partager la souris

- **Pause** dans la barre, `Ctrl+Alt+P`, "pause" ou `elo_combo pause` retient la tâche avant son étape suivante.
  **Continue** (continuer, ou "continue") reprend au même endroit : le processus du modèle et sa conversation restent
  ouverts.
- **Dicter retient aussi la tâche**, depuis le double Ctrl jusqu'à la fin de la transcription de votre texte. L'agent
  reçoit le texte avant son étape suivante et abandonne les étapes qu'il avait prévues sans lui. Esc, ou un
  enregistrement sans parole, la laisse continuer. Si le micro s'est coupé tout seul, la tâche attend que vous appuyiez
  sur Entrée ou sur **Continue**.
- **Quand vous bougez la souris, utilisez le pavé tactile ou tapez au clavier**, une tâche sur le bureau attend que vous
  n'y ayez plus touché pendant 3 secondes (`quiet_s`), puis ramène sa fenêtre et continue. Le menu de la zone de
  notification permet de désactiver ce comportement. Les saisies de l'agent sont reconnues parce qu'elles viennent du
  périphérique virtuel de ydotool. Les tâches du navigateur en arrière-plan n'attendent pas.
- **Il continue de réfléchir entre-temps.** Il regarde la fenêtre de la tâche et prépare l'étape suivante, pour qu'elle
  soit prête quand vous vous arrêtez. Cela fonctionne aussi pendant que vous utilisez une autre fenêtre, sauf si la
  fenêtre de la tâche est réduite.
- **Les images d'une fenêtre recouverte** nécessitent une autorisation de KWin. `install.sh` la donne à une copie séparée
  de l'interpréteur Python, `~/.local/share/elo_combo/bin/elo_combo-capture`. elo_combo ne l'utilise que pour la fenêtre
  de la tâche et seulement si vous avez autorisé cette application, mais n'importe quel programme exécuté sous votre
  compte pourrait aussi lancer cette copie. Pour désactiver cette possibilité, supprimez la copie : l'agent attend alors
  que la fenêtre de la tâche soit au premier plan.
- Si la fenêtre de la tâche a le même aspect qu'avant, l'étape prévue s'exécute. Si vous avez fait défiler ou modifié
  quelque chose, le modèle reçoit d'abord une nouvelle vue de l'écran, dans la même conversation. Une étape déjà en
  cours n'est pas coupée en deux.

## En cas de problème

Les contrôles sont lus via AT-SPI dans un processus auxiliaire séparé (`a11y.py`). S'il plante ou si le bus
d'accessibilité disparaît, l'application continue de fonctionner et lit la fenêtre par OCR ; le regard suivant démarre
un nouveau processus auxiliaire. Un plantage de l'application elle-même écrit une trace de pile sur stderr, et la tâche
peut être reprise. Pour conserver un journal, démarrez l'application avec
`elo_combo 2>> ~/.local/state/elo_combo.log`. Le journal contient des parties de vos demandes et de l'écran.

## Arrêter une tâche

Appuyez deux fois sur Esc en moins d'une seconde dans n'importe quelle fenêtre (`"double_esc": false` désactive cette
fonction), cliquez sur Stop, ou exécutez `elo_combo stop`. Cette fonction et le double Ctrl lisent le clavier via evdev :
l'utilisateur doit donc faire partie du groupe `input`.

## Modèles

Outre Claude, le menu des modèles liste les modèles Codex (nécessite la CLI `codex` connectée avec ChatGPT) et les
modèles installés dans un Ollama local. Codex fonctionne via `codex app-server` avec ses outils désactivés ; le contenu
de la fenêtre et les captures d'écran sont envoyés à OpenAI. Avec Ollama, rien ne quitte l'ordinateur.

Le menu affiche tous les modèles Claude que votre compte propose dans la CLI `claude`, les plus anciens dans un sous-menu. Les noms
longs sont raccourcis dans la barre ; survolez-les pour voir le nom complet.

## Fenêtres sans contrôles

Firefox liste tout ce dont l'agent a besoin sans capture d'écran : contrôles, champs, images et texte de la partie
visible de la page. C'est le meilleur navigateur pour les tâches sur le bureau ; ceux basés sur Chromium sont lus à
partir d'une image.

Les applications basées sur Chromium (Brave, Chrome, Electron) n'exposent aucun contrôle via AT-SPI, sauf si elles sont
lancées avec `--force-renderer-accessibility`. Quand une fenêtre liste moins de 8 contrôles, son texte est lu avec
Tesseract, dans la langue de l'application si ses données sont installées, et proposé sous forme d'éléments cliquables.
Cela prend environ 1 s par regard et ne détecte ni les icônes ni les champs vides, pour lesquels le modèle demande une
capture d'écran. `"ocr": false` désactive cette fonction.

## Consommation de tokens

La barre affiche les tokens utilisés par la tâche en cours et aujourd'hui (nouvelle entrée + sortie, lectures du cache
à part). Survolez-la pour voir le détail par modèle et une estimation aux tarifs publics de l'API. Les totaux
quotidiens sont conservés dans `~/.local/state/elo_combo-usage.json`.

Les deux anneaux de la barre montrent la part utilisée de votre forfait Claude ou Codex : l'anneau extérieur pour la limite de
5 heures, l'anneau intérieur pour la semaine. Ils deviennent jaunes à 75 % et rouges à 90 %. Survolez-les pour voir quand les limites se
renouvellent, cliquez pour actualiser. Les chiffres viennent des CLI `claude` et `codex` et ne consomment aucun token. Avec une clé d'API
ou un modèle local, il n'y a pas d'anneaux.

## Contribuer

Exécutez `git config core.hooksPath .githooks` une fois après le clonage. Les commits qui contiennent des clés, des mots
de passe, votre adresse e-mail git globale ou des chemins vers votre dossier personnel sont alors bloqués. Voir
`.githooks/check.py` pour les détails et pour ajouter vos propres mots privés.

## Comparaison avec l'original pour macOS

Il s'agit d'une réécriture en Python de l'idée à l'origine de [Hyperglide](https://github.com/Szewowsky/Hyperglide), une
application macOS en Swift. Elle conserve le langage d'actions et la manière d'utiliser Claude Code. Les parties qui
n'existent que sous macOS ont été remplacées :

| Hyperglide pour macOS | elo_combo |
| --- | --- |
| Barre de commande AppKit/SwiftUI | Barre PyQt6 sans cadre, placée et maintenue au premier plan par un script KWin |
| API Accessibility (lecture des contrôles) | AT-SPI (`gi.repository.Atspi`) |
| Clics et saisie CGEvent | D'abord les actions AT-SPI, puis `ydotool` (uinput) ; texte non ASCII via `wl-copy` + collage |
| Liste des fenêtres, focus, position du pointeur | Scripts KWin à usage unique qui répondent via D-Bus |
| ScreenCaptureKit | `spectacle` (fenêtre active, sans décorations), ScreenShot2 de KWin pour une fenêtre recouverte |
| `claude -p --input-format stream-json` | Mêmes options, les commandes s'exécutent pendant que la réponse arrive |
| Raccourci clavier global | KGlobalAccel via D-Bus, `Ctrl+Alt+H` par défaut |
| Voix (Parakeet, Apple Speech) | Double appui sur Ctrl : enregistre le micro avec `pw-record`, transcrit avec `handy --transcribe-file` (le modèle local de Handy), envoie le texte. Un appui sur Ctrl arrête, Esc annule. Le micro se coupe tout seul après 2 minutes de silence (`dictation_silence_s`) ou 10 minutes au total (`dictation_max_s`) ; le texte attend alors Entrée dans la barre |

Non porté : les dessins à l'écran (`arrow`, `box`, ... deviennent du texte), la vérification indépendante du modèle pour
les boutons Send et Delete, la conversation continue, OpenCode et les fournisseurs à clé d'API.

## Licence

MIT, voir [LICENSE](../LICENSE). Basé sur [Hyperglide](https://github.com/Szewowsky/Hyperglide) pour macOS,
lui-même basé sur [Glide](https://github.com/kendrekaran/glide). Les deux sont sous licence MIT.
