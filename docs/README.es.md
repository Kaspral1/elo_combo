<p align="center"><img src="images/banner.png" alt="elo_combo. Don't click. Just say it."></p>

# elo_combo

**No hagas clic. Dilo. Tu ordenador hace lo que dices.**

[English](../README.md) · [Polski](README.pl.md) · [Deutsch](README.de.md) · **Español** ·
[Français](README.fr.md) · [Português (Brasil)](README.pt-BR.md) · [简体中文](README.zh-CN.md) ·
[日本語](README.ja.md)

Dile a tu escritorio Linux qué hacer, con la voz o por escrito, y un modelo de IA lo hace con tu ratón, tu teclado y tus
ventanas. Para KDE Plasma 6 en Wayland. Funciona con Claude, Codex o un modelo local de Ollama. La interfaz está en
inglés y en polaco.

<img src="images/bar-question.png" width="700" alt="La barra durante una tarea: elo_combo pregunta si puede usar Firefox">

<img src="images/bar-reply.png" width="700" alt="La barra después de una tarea, con la respuesta">

## Cómo funciona

1. **Tú pides.** Pulsa `Ctrl+Alt+H` y escribe, o pulsa Ctrl dos veces y habla.
2. **Observa.** La aplicación enumera los botones, los campos y el texto de la ventana activa. Si la ventana no los
   expone, lee el texto a partir de una imagen. El modelo también puede pedir una captura de pantalla.
3. **El modelo responde con comandos cortos**, como `click #12` o `type "hello"`. Se ejecutan mientras la respuesta
   todavía está llegando.
4. **Vuelve a observar** y sigue hasta que la tarea está terminada. Puedes ampliar la petición, pausarla o detenerla en
   cualquier momento.

Una tarea también puede ejecutarse en un navegador oculto aparte mientras tú sigues trabajando. Las peticiones sencillas,
como "new tab" (pestaña nueva), se ejecutan sin modelo.

**Antes de usarlo:**

- La aplicación pregunta antes de que el modelo vea o use un programa, y lo comprueba en el código. Puedes permitir un
  programa de forma permanente.
- Al modelo se le indica que pregunte antes de enviar, comprar o borrar algo. El código no lo impone, así que vigila las
  tareas importantes.
- El contenido de la ventana, y las capturas de pantalla cuando se usan, se envían al proveedor del modelo: Anthropic en
  el caso de Claude, OpenAI en el de Codex. Con Ollama se quedan en tu equipo.

## Requisitos

KDE Plasma 6 en Wayland, `python3-pyqt6`, `python3-gi`, `gir1.2-atspi-2.0`, `python3-evdev`, `ydotool` con `ydotoold`
en ejecución y acceso de escritura a `/dev/uinput`, `spectacle`, `wl-clipboard`, `qdbus6`, `busctl` y la CLI de Claude
Code (`claude`) con la sesión iniciada. Python 3.11 o posterior.

Opcional:

- `tesseract-ocr`, y `tesseract-ocr-pol` para polaco: ventanas sin controles
- `pw-record` (`pipewire-bin`) y [Handy](https://github.com/cjpais/Handy): dictado
- Brave, Chrome o Chromium: el navegador en segundo plano
- `bubblewrap`: los scripts del agente
- `pdftotext` (`poppler-utils`): lectura de archivos PDF
- Piper o `spd-say`: lectura de las respuestas en voz alta

## Instalación

```sh
git clone https://github.com/Kaspral1/elo_combo.git
cd elo_combo
./install.sh
elo_combo          # inicia la aplicación de la bandeja
elo_combo toggle   # muestra u oculta la barra (asignado a Ctrl+Alt+H)
elo_combo history  # abre el historial de todas las tareas
elo_combo files    # abre la carpeta del agente
elo_combo notes    # abre la ventana de notas
elo_combo settings # permisos y programación
```

`install.sh` enlaza `~/.local/bin/elo_combo`, añade una entrada de menú y una entrada de inicio automático,
y activa el servicio de usuario `ydotool`. En la primera ejecución, la aplicación configura el ratón virtual de ydotoold
con un perfil de aceleración plano para que los movimientos relativos sean 1:1.

La configuración está en `~/.config/elo_combo/config.json` (`model`, `effort`, `max_steps`, `bar_pos`,
`custom_instructions`, `shortcut`, `language`).

### Idioma

La aplicación sigue el idioma del sistema: polaco en un sistema en polaco, inglés en cualquier otro. Puedes elegirlo tú
en **⚙** > **Language** (idioma); el cambio se aplica cuando vuelves a iniciar la aplicación. Las frases sencillas de más
abajo se entienden en los dos idiomas en cualquier momento. Las peticiones al modelo pueden estar en cualquier idioma que
este conozca. El dictado depende de los idiomas de tu modelo de Handy.

### Actualizar desde hyperglide-linux

Ese era el nombre anterior de este proyecto. Vuelve a clonar este repositorio y ejecuta `./install.sh`. El script cierra
la aplicación antigua, traslada a los nombres nuevos su configuración, permisos, historial y demás datos y la carpeta del
agente, y elimina el comando, las entradas de menú y de inicio automático, los atajos y el auxiliar de captura antiguos.
Si ya existe una carpeta nueva, la antigua se deja donde está y el script lo indica.

## Sin modelo

Estas acciones se ejecutan en el equipo y no consumen tokens. Las frases funcionan escritas o dictadas. El
[README en polaco](README.pl.md) enumera las frases en polaco.

| Di | Qué ocurre |
| --- | --- |
| "new tab", "refresh", "go back" | Atajos del navegador, solo cuando hay un navegador en primer plano |
| "scroll down", "again" | Desplaza la ventana activa; se puede repetir durante 30 s |
| "undo", "copy", "paste" | Ctrl+Z, C, V; en los terminales se dejan al modelo |
| "open Dolphin", "open wikipedia.org" | Cambia a una aplicación con ese nombre exacto o la inicia; abre la página |
| "save note. Text" | Guarda una nota de texto |
| "save this", "save this with a note. Description" | Guarda una captura del monitor que está bajo el puntero |
| "save selection", "save clipboard" | Guarda el texto o la imagen seleccionados o copiados (nunca contraseñas) |
| "show notes", "copy the last note" | Abre la ventana de notas; copia la nota más reciente |
| "save macro NAME" | Guarda la última tarea terminada |
| "NAME" o "run macro NAME" | La reproduce |
| "show macros", "delete macro NAME" | Enumera las macros; mueve una a `macros/usuniete` |
| "run macro NAME every day at 8:00" | La programa; también "on weekdays", "on Mondays and Wednesdays", "at 8 pm" |
| "stop running macro NAME", "show schedule" | La quita de la programación; abre la programación |
| "revoke full access", "access settings" | Vuelve a preguntar; abre la configuración |

Todo lo demás va al modelo. Puedes desactivar las acciones instantáneas con `"instant_commands": false`.

Una macro reproduce los pasos grabados y vuelve a buscar los botones por su función y su nombre. Los puntos en los que se
hizo clic por coordenadas solo se reproducen en una ventana de la misma aplicación y del mismo tamaño. Si un paso no se
puede ejecutar, el modelo termina la tarea. Si la tarea grabada terminó con una respuesta, la macro no
reproduce los pasos: el modelo hace la tarea de nuevo cada vez. Las
confirmaciones se piden en cada ejecución. Las macros conservan el texto que se escribió, así que no grabes contraseñas.

Las notas y las macros son archivos locales sin cifrar en `~/.local/share/elo_combo/`.

## Configuración

Se abre con el botón **⚙** de la barra, "Settings" (configuración) en el menú de la bandeja, "elo_combo settings" dicho a la barra, o
el comando `elo_combo settings`.

<img src="images/settings-general.png" width="600" alt="Configuración, pestaña General">

La primera pestaña contiene:

- **Language** (idioma) de la aplicación.
- **Step limit** (límite de pasos) de una tarea: 40, 80 (predeterminado), 150, 300 o ninguno. Se aplica de inmediato,
  también durante una tarea. Una tarea que lo alcanza se puede reanudar. Las esperas no cuentan. Con cualquier límite,
  una tarea termina tras 5 respuestas seguidas que no se han podido ejecutar.
- **Thinking** (razonamiento, `effort`) y **standing instructions** (instrucciones permanentes) para el modelo, ambos a
  partir de la siguiente tarea.
- **Screenshots** (capturas de pantalla) para el modelo: cuando haga falta (predeterminado), siempre o nunca, y su
  tamaño: 800, 1120 (predeterminado) o 1568 píxeles. Con "never" (nunca), el modelo solo recibe la lista de controles y
  el texto, así que no puede valorar imágenes ni iconos.
- Las acciones instantáneas, la pausa cuando usas el ratón y el inicio con el sistema.

**Commands** (comandos) guarda tus propias frases: una corta equivale a una petición completa. **Voice and shortcuts** (voz
y atajos) reúne la lectura de las respuestas en voz alta, cuándo se apaga el micrófono y los atajos globales. Los permisos
y la programación tienen sus propias pestañas. El resto de opciones está en `config.json`.

**Appearance** tiene la opacidad del fondo de la barra (el texto sigue siendo totalmente visible) y **Keep the bar above all windows**.
Si la desactivas, la barra es una ventana normal: otras pueden taparla y aparece en la barra de tareas. Pasa al frente cuando el agente
pregunta algo.

Los cambios esperan hasta que pulses **Apply**; la ventana lo indica y muestra cuándo se han guardado. **Undo changes** los descarta.
Solo la programación se guarda al momento.

### Lectura en voz alta

Las respuestas se leen en este equipo, sin tokens ni internet. Con [Piper](https://github.com/OHF-Voice/piper1-gpl)
la voz suena natural; sin él se usa `spd-say` del sistema. Mientras se lee una respuesta, **Silence** (silencio) en la
barra (o `elo_combo quiet`) calla esa respuesta y la tarea continúa. **Read replies aloud** (leer las respuestas en voz
alta) en el menú de la bandeja desactiva la lectura de forma permanente. elo_combo busca las voces de Piper aquí, `en_*`
en la aplicación en inglés y `pl_*` en la aplicación en polaco:

```sh
python3 -m venv ~/.local/share/piper-tts/venv
~/.local/share/piper-tts/venv/bin/pip install piper-tts
mkdir -p ~/.local/share/piper-tts/voices   # en_US-*.onnx y en_US-*.onnx.json de huggingface.co/rhasspy/piper-voices
```

### Dictar en la aplicación de Claude

`Ctrl+Alt+M` funciona en cualquier ventana: trae al frente la última ventana de Claude usada y pulsa su propia tecla de
dictado, Ctrl+D. Vuelve a pulsarlo para terminar el dictado. Una tarea de escritorio espera hasta que envíes el mensaje
con Enter o salgas de esa ventana.

## Mover la barra

Arrastra la barra por **⠿** o por su fondo vacío. Haz clic en **⠿** para elegir una de seis posiciones. La posición se
recuerda (en relación con la pantalla); la barra se abre ahí, en la pantalla donde esté el puntero. Cerca del borde
inferior crece hacia arriba. Cuando el agente tiene que hacer clic debajo de la barra, esta sigue saltando al otro borde.

## Permisos de las aplicaciones

Antes de que el modelo vea o use una aplicación, elo_combo pregunta: en ningún caso, para esta tarea o siempre.
Esto se comprueba en el código antes de cada observación y de cada acción, escriba lo que escriba el modelo. Cámbialo en
la configuración (menú de la bandeja o `elo_combo settings`):

<img src="images/settings-access.png" width="600" alt="Configuración, pestaña App access">

- **Ask about every app** (preguntar por cada aplicación, predeterminado). Las aplicaciones permitidas de forma
  permanente aparecen en una lista y se pueden quitar. Los terminales se rechazan, salvo que actives que también se
  pregunte por ellos.
- **Full access** (acceso total). Sin preguntas, terminales incluidos. También es una casilla en el menú de la bandeja.
  Desactivarlo surte efecto de inmediato, también durante una tarea. Solo se puede activar con un clic.

Puedes permitir aplicaciones antes de una tarea: la lista muestra las aplicaciones por las que el agente ya ha preguntado,
después las abiertas y después todas las instaladas. Se abre con "Agent's permissions" (permisos del agente) en el menú de
la bandeja, o diciendo "permissions" a la barra.

El agente no puede ampliar sus propios permisos. Un clic en un control de permisos se ignora cuando coincide con la
entrada del propio agente, y los permisos escritos en `config.json` sin pasar por la ventana de configuración se descartan
en el siguiente arranque. Un terminal es la excepción: con él, el agente puede hacer todo lo que puedes hacer tú. KRunner
cuenta como terminal.

Las ventanas de contraseña y autorización (polkit, KWallet, pinentry) y las ventanas del propio elo_combo están
bloqueadas en los dos modos. Los selectores de archivos y los avisos para compartir pantalla usan una misma ventana del
sistema, así que elo_combo pregunta por ella en cada tarea. Las frases instantáneas como "paste" son órdenes tuyas y no se
consultan. Una aplicación con un terminal integrado (un IDE, por ejemplo) cuenta como una aplicación normal.

## Programación

Las macros programadas se ejecutan mientras elo_combo está en marcha, tras un aviso de 10 segundos (Esc dos veces las
cancela). Una ejecución que se haya retrasado más de 30 minutos se omite. Las macros de escritorio esperan hasta que la
pantalla esté desbloqueada. Una pregunta a la que nadie responde en 5 minutos cuenta como "no". La programación está en
`~/.config/elo_combo/schedule.json`.

## Navegador en segundo plano

Di "in the background" (en segundo plano) antes de una petición, o pulsa **Background** en la barra, y la tarea se ejecuta
en un navegador oculto aparte (Brave, Chrome o Chromium) mientras tú sigues usando el equipo. Al mismo tiempo puede
ejecutarse una tarea de escritorio. El navegador se controla a través de una tubería DevTools privada y tiene su propio
perfil en `~/.local/share/elo_combo/browser`, así que al principio no tiene ninguna sesión iniciada. Para iniciar sesión,
elige "Task browser: show and sign in" en el menú de la bandeja, inicia sesión y cierra la ventana. Allí el agente no puede
escribir en campos de contraseña, abrir archivos locales ni descargar. Se cierra tras 10 minutos de inactividad.

## Ahorro de tokens

- **Esperar no cuesta nada.** `wait change` compara imágenes pequeñas de la ventana una vez por segundo, sin el
  modelo, hasta que algo ha cambiado y vuelve a estar quieto. Un cursor parpadeante se ignora. Si mientras tanto
  trabajas en otra ventana, elo_combo vuelve a la ventana de la tarea para mirar cuando se cumple ese tiempo.
  Un `wait` simple de 0,8 segundos o más también termina antes si la ventana ha cambiado y vuelve a estar quieta.
- **Tú marcas el ritmo.** El control deslizante "Check the screen every" (revisar la pantalla cada) de la barra es la
  espera máxima antes de que el modelo vuelva a mirar: de 2 a 120 segundos, 2 de forma predeterminada. Se aplica de
  inmediato, también durante una tarea, y también con la voz: "check every 20 seconds". Un valor corto es más rápido
  pero consume más tokens; uno largo conviene a trabajos lentos como generar imágenes. Si la pantalla cambia y se
  estabiliza antes, la espera termina antes. "auto" deja el tiempo en manos del modelo. Las macros conservan sus propias
  esperas.
- **El modelo puede esperar más por su cuenta.** Cuando inicia algo que tarda minutos (un vídeo, una exportación, una
  subida), usa `wait long 420` con su propia estimación, hasta una hora, y el control deslizante no la acorta. Aun así,
  mira antes si la pantalla cambia y se estabiliza. Si mueves el control durante una espera así, este toma el mando de
  inmediato.
- **Puedes terminar una espera.** Mientras el agente espera, la barra muestra **Ready now** (ya está listo). Haz clic (o
  di "ready") cuando el resultado esté ahí: el agente mira la pantalla de inmediato y continúa.
- **Una pantalla sin cambios no se envía dos veces.** Cuando la mayor parte de la lista es igual que en la observación
  anterior, el modelo solo recibe lo que es nuevo, se ha movido o ha desaparecido. Una de cada seis listas se vuelve a
  enviar entera. El navegador en segundo plano siempre envía listas completas.
- **Las conversaciones largas se acortan.** Por encima de 40,000 tokens, el modelo se escribe unas notas breves y la
  tarea continúa en una conversación nueva con esas notas, la lista de pasos y la pantalla actual. Cambia el umbral con
  `compact_tokens` en `config.json`.
- **Una petición nueva empieza limpia**, con un breve registro de las tres últimas tareas. Una petición que se refiere a
  la anterior ("now do the same...", es decir, ahora haz lo mismo; "fix that", arregla eso) conserva la conversación
  hasta 50 minutos.
- **Las capturas de pantalla se reducen** a 1120 píxeles (960 en el navegador en segundo plano). El modelo puede pedir una
  completa.

## Retomar una tarea

El estado de una tarea se guarda después de cada paso, así que cerrar la aplicación, un fallo, un reinicio o pulsar Esc
dos veces no hacen que se pierda. La barra muestra entonces "Unfinished task" (tarea sin terminar) con **Resume**
(reanudar) y **Discard** (descartar); "resume" o "continue the task" hacen lo mismo. El agente vuelve a la ventana o a la
página en la que estaba trabajando, comprueba qué está ya hecho y continúa. También se conservan registros de las tres
últimas tareas, así que "continue" funciona también después de una tarea que terminó.

Los archivos están en `~/.local/share/elo_combo/tasks` (solo tú puedes leerlos) y se ignoran pasados 3 días.
"New conversation" (conversación nueva) en el menú de la bandeja los borra.

## Historial

"History" (historial) en el menú de la bandeja, "show history", **All conversations** (todas las conversaciones) en el
historial de la barra o `elo_combo history` abren todas las tareas anteriores: lo que pediste, las respuestas, las
preguntas y, si lo solicitas, los pasos. Puedes buscar, copiar y mover entradas sueltas a la papelera. "New conversation"
no lo borra.

El agente también puede consultarlo: usa `history "words"` cuando haces referencia a algo anterior. Solo se envían al
modelo las partes que coinciden. Los archivos están en `~/.local/share/elo_combo/history`, y solo tú puedes leerlos.
Contienen el texto que escribió el agente.

## La carpeta del agente

El agente guarda archivos en `elo_combo`, dentro de tu carpeta de documentos (por ejemplo `~/Documents/elo_combo`; cámbiala
con `files_dir`). Si esa carpeta es una copia clonada de este proyecto, se usa `elo_combo-files`. Ábrela con "Agent's
files" (archivos del agente) en el menú de la bandeja, "show the agent's files" o `elo_combo files`.

Los nombres de las carpetas están en polaco en los dos idiomas de la aplicación.

| Carpeta | Qué pone el agente en ella |
| --- | --- |
| `dla-agenta` (para el agente) | nada: esta es para tus archivos |
| `dokumenty` (documentos) | resultados terminados para ti: investigaciones, comparaciones, textos largos |
| `zadania` (tareas) | datos de trabajo de tareas largas, una subcarpeta para cada una |
| `skrypty` (scripts) | scripts que puede volver a usar |
| `wiedza` (conocimiento) | lecciones breves sobre sitios web y aplicaciones |

- **Tus archivos.** Déjalos en `dla-agenta` y di, por ejemplo, "I gave you a file, summarize it" (te he dado un archivo,
  resúmelo). El agente recibe la lista de sus archivos con cada petición (también con una añadida durante una tarea) y
  solo los lee. Entiende texto, PDF (`pdftotext`), Word, Excel, PowerPoint, OpenDocument e imágenes. Copia allí los
  archivos: los enlaces no se siguen.
- **Menos tokens.** Los datos van a un archivo por lotes en lugar de quedarse en la conversación. El agente busca en los
  archivos las líneas que necesita, y un script puede contar u ordenar una lista larga sin que el modelo la lea. En el
  navegador en segundo plano puede guardar el texto de una página entera sin leerlo. Leer un archivo no vuelve a enviar la
  pantalla.
- **Aprende.** Las lecciones cuyo nombre de archivo coincide con la petición, la ventana o la página se entregan al modelo
  al principio de una tarea, con un máximo de 3000 caracteres. Puedes editarlas o borrarlas.
- **Límites.** El agente solo puede indicar rutas dentro de esta carpeta y no puede borrar nada. Las versiones anteriores
  de los archivos que reemplaza se conservan en `.wersje`; bórralas tú si ocupan demasiado espacio. El contenido que lee
  se envía al modelo.
- **Los scripts** (`.py`, `.sh`) se ejecutan sin preguntar, pero en un entorno aislado (`bubblewrap`): esta carpeta en
  solo lectura, sin red, sin ninguno de tus otros archivos y durante un máximo de 60 segundos. Sin `bubblewrap` no se
  ejecutan.

## Pausar y compartir el ratón

- **Pause** (pausa) en la barra, `Ctrl+Alt+P`, "pause" o `elo_combo pause` retienen la tarea antes de su siguiente paso.
  **Continue** (continuar; o "continue") sigue desde el mismo punto: el proceso del modelo y su conversación permanecen
  abiertos.
- **Dictar también retiene la tarea**, desde el doble Ctrl hasta que tu texto se ha transcrito. El agente recibe el texto
  antes de su siguiente paso y descarta los pasos que había planeado sin él. Esc, o una grabación sin voz, dejan que
  continúe. Si el micrófono se apagó solo, la tarea espera hasta que pulses Enter o **Continue**.
- **Cuando mueves el ratón, usas el panel táctil o escribes**, una tarea de escritorio espera hasta que los hayas dejado
  quietos durante 3 segundos (`quiet_s`), después trae de vuelta su ventana y continúa. El menú de la bandeja permite
  desactivarlo. La entrada del propio agente se distingue porque procede del dispositivo virtual de ydotool. Las tareas
  del navegador en segundo plano no esperan.
- **Mientras tanto sigue pensando.** Mira la ventana de la tarea y planea el siguiente paso, de modo que el paso está
  listo cuando paras. Esto también funciona mientras usas otra ventana, salvo que la ventana de la tarea esté minimizada.
- **Las imágenes de una ventana tapada** necesitan un permiso de KWin. `install.sh` se lo concede a una copia aparte del
  intérprete de Python, `~/.local/share/elo_combo/bin/elo_combo-capture`. elo_combo la usa solo para la ventana de la
  tarea y solo si permitiste esa aplicación, pero cualquier programa que se ejecute con tu usuario también podría iniciar
  esa copia. Para desactivarlo, elimina la copia: el agente esperará entonces hasta que la ventana de la tarea esté en
  primer plano.
- Si la ventana de la tarea se ve igual que antes, se ejecuta el paso planeado. Si has desplazado o cambiado algo, el
  modelo recibe primero una nueva vista de la pantalla, en la misma conversación. Un paso que ya se está ejecutando no se
  corta a la mitad.

## Si algo falla

Los controles se leen a través de AT-SPI en un proceso auxiliar aparte (`a11y.py`). Si este falla o el bus de
accesibilidad desaparece, la aplicación sigue en marcha y lee la ventana con OCR; la siguiente observación inicia un
auxiliar nuevo. Un fallo de la propia aplicación escribe una traza de la pila en stderr, y la tarea se puede reanudar.
Para conservar un registro, inicia la aplicación con `elo_combo 2>> ~/.local/state/elo_combo.log`. El registro contiene
partes de tus peticiones y de la pantalla.

## Detener una tarea

Pulsa Esc dos veces en menos de un segundo en cualquier ventana (`"double_esc": false` lo desactiva), haz clic en Stop
(detener) o ejecuta `elo_combo stop`. Esta función y el doble Ctrl leen el teclado mediante evdev, así que el usuario debe
pertenecer al grupo `input`.

## Modelos

Además de Claude, el menú de modelos muestra los modelos de Codex (requiere la CLI `codex` con la sesión iniciada con
ChatGPT) y los modelos instalados en un Ollama local. Codex funciona a través de `codex app-server` con sus herramientas
desactivadas; el contenido de la ventana y las capturas de pantalla se envían a OpenAI. Con Ollama nada sale del equipo.

El menú muestra todos los modelos de Claude que tu cuenta ofrece en la CLI `claude`, con los antiguos en un submenú. Los nombres
largos se acortan en la barra; pasa el ratón por encima para ver el nombre completo.

## Ventanas sin controles

Firefox enumera todo lo que el agente necesita sin captura de pantalla: controles, campos, imágenes y el texto de la parte
visible de la página. Es el mejor navegador para tareas de escritorio; los basados en Chromium se leen a partir de una
imagen.

Las aplicaciones basadas en Chromium (Brave, Chrome, Electron) no exponen controles por AT-SPI a menos que se inicien con
`--force-renderer-accessibility`. Cuando una ventana enumera menos de 8 controles, su texto se lee con Tesseract, en el
idioma de la aplicación si sus datos están instalados, y se ofrece como elementos en los que se puede hacer clic. Esto
tarda alrededor de 1 s por observación y no detecta los iconos ni los campos vacíos, para los que el modelo pide una
captura de pantalla. `"ocr": false` lo desactiva.

## Uso de tokens

La barra muestra los tokens usados por la tarea actual y los de hoy (entrada nueva + salida, las lecturas de caché por
separado). Pasa el puntero por encima para ver un desglose por modelo y una estimación según los precios de lista de la
API. Los totales diarios se guardan en `~/.local/state/elo_combo-usage.json`.

Los dos anillos de la barra muestran cuánto has usado de tu plan de Claude o Codex: el exterior, del límite de 5 horas; el interior,
del semanal. Se ponen amarillos al 75 % y rojos al 90 %. Pasa el ratón por encima para ver cuándo se renuevan los límites y haz clic para
actualizarlos. Los números vienen de las CLI `claude` y `codex` y no gastan tokens. Con una clave de API o un modelo local no hay anillos.

## Contribuir

Ejecuta `git config core.hooksPath .githooks` una vez después de clonar. Así se detienen los commits que contienen claves,
contraseñas, tu correo global de git o rutas a tu carpeta personal. Consulta `.githooks/check.py` para ver los detalles y
cómo añadir tus propias palabras privadas.

## Comparación con el original para macOS

Esto es una reescritura en Python de la idea de [Hyperglide](https://github.com/Szewowsky/Hyperglide), una aplicación para
macOS escrita en Swift. Conserva el lenguaje de acciones y la forma de usar Claude Code. Las partes que solo existen en
macOS se han sustituido:

| Hyperglide para macOS | elo_combo |
| --- | --- |
| Barra de comandos con AppKit/SwiftUI | Barra PyQt6 sin marco, colocada y mantenida encima por un script de KWin |
| Accessibility API (lectura de controles) | AT-SPI (`gi.repository.Atspi`) |
| Clics y escritura con CGEvent | Primero acciones de AT-SPI, después `ydotool` (uinput); texto no ASCII con `wl-copy` + pegar |
| Lista de ventanas, foco, posición del puntero | Scripts de KWin de un solo uso que responden por D-Bus |
| ScreenCaptureKit | `spectacle` (ventana activa, sin decoraciones), ScreenShot2 de KWin para una ventana tapada |
| `claude -p --input-format stream-json` | Las mismas opciones, los comandos se ejecutan mientras llega la respuesta |
| Atajo global | KGlobalAccel por D-Bus, `Ctrl+Alt+H` de forma predeterminada |
| Voz (Parakeet, Apple Speech) | Doble pulsación de Ctrl: graba el micrófono con `pw-record`, transcribe con `handy --transcribe-file` (el modelo local de Handy) y envía el texto. Pulsa Ctrl una vez para parar, Esc cancela. El micrófono se apaga solo tras 2 minutos de silencio (`dictation_silence_s`) o 10 minutos en total (`dictation_max_s`); el texto espera entonces en la barra a que pulses Enter |

Sin portar: los dibujos en pantalla (`arrow`, `box`, ... se convierten en texto), la comprobación de los botones Send y
Delete independiente del modelo, la conversación continua, OpenCode y los proveedores con clave de API.

## Licencia

MIT, consulta [LICENSE](../LICENSE). Basado en [Hyperglide](https://github.com/Szewowsky/Hyperglide) para macOS,
que a su vez se basa en [Glide](https://github.com/kendrekaran/glide). Ambos tienen licencia MIT.
