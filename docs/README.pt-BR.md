<p align="center"><img src="images/banner.png" alt="elo_combo. Don't click. Just say it."></p>

# elo_combo

**Não clique. É só falar. O seu computador faz o que você diz.**

[English](../README.md) · [Polski](README.pl.md) · [Deutsch](README.de.md) · [Español](README.es.md) ·
[Français](README.fr.md) · **Português (Brasil)** · [简体中文](README.zh-CN.md) ·
[日本語](README.ja.md)

Diga ao seu desktop Linux o que fazer, por voz ou texto, e um modelo de IA faz isso com o seu mouse, teclado e janelas.
Para KDE Plasma 6 no Wayland. Funciona com Claude, Codex ou um modelo local do Ollama. A interface está em
inglês e polonês.

<img src="images/bar-question.png" width="700" alt="A barra durante uma tarefa: o elo_combo pergunta se pode usar o Firefox">

<img src="images/bar-reply.png" width="700" alt="A barra depois de uma tarefa, com a resposta">

## Como funciona

1. **Você pede.** Pressione `Ctrl+Alt+H` e digite, ou toque duas vezes em Ctrl e fale.
2. **Ele olha.** O aplicativo lista os botões, campos e textos da janela ativa. Se a janela não os expõe, ele lê o
   texto a partir de uma imagem. O modelo também pode pedir uma captura de tela.
3. **O modelo responde com comandos curtos**, como `click #12` ou `type "hello"`. Eles são executados enquanto a resposta
   ainda está chegando.
4. **Ele olha de novo** e continua até a tarefa terminar. Você pode complementar o pedido, pausá-lo ou pará-lo a
   qualquer momento.

Uma tarefa também pode rodar em um navegador oculto separado enquanto você continua trabalhando. Pedidos simples, como
"new tab" (nova aba), são executados sem modelo.

**Antes de usar:**

- O aplicativo pergunta antes que o modelo veja ou use um programa, e verifica isso no código. Você pode liberar um
  programa de forma permanente.
- O modelo é instruído a perguntar antes de enviar, comprar ou apagar algo. O código não impõe isso, então acompanhe
  as tarefas importantes.
- O conteúdo da janela, e as capturas de tela quando usadas, vão para o provedor do modelo: Anthropic no caso do Claude,
  OpenAI no caso do Codex. Com o Ollama, eles ficam no seu computador.

## Requisitos

KDE Plasma 6 no Wayland, `python3-pyqt6`, `python3-gi`, `gir1.2-atspi-2.0`, `python3-evdev`, `ydotool` com `ydotoold`
em execução e acesso de escrita a `/dev/uinput`, `spectacle`, `wl-clipboard`, `qdbus6`, `busctl` e a CLI do Claude Code
(`claude`) com login feito. Python 3.11 ou mais recente.

Opcional:

- `tesseract-ocr`, e `tesseract-ocr-pol` para polonês: janelas sem controles
- `pw-record` (`pipewire-bin`) e [Handy](https://github.com/cjpais/Handy): ditado
- Brave, Chrome ou Chromium: o navegador em segundo plano
- `bubblewrap`: os scripts do agente
- `pdftotext` (`poppler-utils`): leitura de arquivos PDF
- Piper ou `spd-say`: leitura das respostas em voz alta

## Instalação

```sh
git clone https://github.com/Kaspral1/elo_combo.git
cd elo_combo
./install.sh
elo_combo          # inicia o aplicativo na bandeja
elo_combo toggle   # mostra ou oculta a barra (atalho Ctrl+Alt+H)
elo_combo history  # abre o histórico de todas as tarefas
elo_combo files    # abre a pasta do agente
elo_combo notes    # abre a janela de notas
elo_combo settings # permissões e agendamento
```

O `install.sh` cria o link `~/.local/bin/elo_combo`, adiciona uma entrada no menu e uma de inicialização automática,
e habilita o serviço de usuário `ydotool`. Na primeira execução, o aplicativo define o mouse virtual do ydotoold
com um perfil de aceleração plano, para que os movimentos relativos sejam 1:1.

As configurações ficam em `~/.config/elo_combo/config.json` (`model`, `effort`, `max_steps`, `bar_pos`,
`custom_instructions`, `shortcut`, `language`).

### Idioma

O aplicativo segue o idioma do sistema: polonês em um sistema em polonês, inglês em qualquer outro. Escolha um você mesmo
em **⚙** > **Language** (idioma); a mudança vale depois que você reiniciar o aplicativo. As frases simples abaixo são
entendidas nos dois idiomas a qualquer momento. Os pedidos ao modelo podem ser feitos em qualquer idioma que ele conheça.
O ditado depende dos idiomas do seu modelo do Handy.

### Atualização a partir do hyperglide-linux

Esse era o nome anterior deste projeto. Clone este repositório novamente e execute `./install.sh`. Ele fecha o aplicativo
antigo, move as configurações, permissões, o histórico e outros dados dele, além da pasta do agente, para os novos nomes,
e remove o comando antigo, as entradas de menu e de inicialização automática, os atalhos e o auxiliar de captura. Se uma
pasta nova já existir, a antiga fica onde está e o script avisa.

## Sem modelo

Estes comandos rodam no computador e não gastam tokens. As frases funcionam digitadas ou ditadas. O
[README em polonês](README.pl.md) lista as frases em polonês.

| Diga | O que acontece |
| --- | --- |
| "new tab", "refresh", "go back" | Atalhos do navegador, somente quando há um navegador em primeiro plano |
| "scroll down", "again" | Rola a janela ativa; repete em até 30 s |
| "undo", "copy", "paste" | Ctrl+Z, C, V; em terminais, fica a cargo do modelo |
| "open Dolphin", "open wikipedia.org" | Alterna para um aplicativo com esse nome exato ou o inicia; abre a página |
| "save note. Text" | Salva uma nota de texto |
| "save this", "save this with a note. Description" | Salva uma captura de tela do monitor onde está o ponteiro |
| "save selection", "save clipboard" | Salva o texto ou a imagem selecionados ou copiados (nunca senhas) |
| "show notes", "copy the last note" | Abre a janela de notas; copia a nota mais recente |
| "save macro NAME" | Salva a última tarefa concluída |
| "NAME" ou "run macro NAME" | Executa a macro novamente |
| "show macros", "delete macro NAME" | Lista as macros; move uma para `macros/usuniete` (macros apagadas) |
| "run macro NAME every day at 8:00" | Agenda a macro; também "on weekdays", "on Mondays and Wednesdays", "at 8 pm" |
| "stop running macro NAME", "show schedule" | Remove a macro do agendamento; abre o agendamento |
| "revoke full access", "access settings" | Volta a perguntar; abre as configurações |

Qualquer outra coisa vai para o modelo. Desative as ações instantâneas com `"instant_commands": false`.

Uma macro repete os passos gravados e encontra os botões novamente pela função e pelo nome. Pontos clicados por
coordenadas só são repetidos em uma janela do mesmo aplicativo e do mesmo tamanho. Se um passo não puder ser executado,
o modelo termina a tarefa. Se a tarefa gravada terminou com uma resposta, a macro não repete os
passos: o modelo faz a tarefa de novo a cada vez. As confirmações são
pedidas em toda execução. As macros guardam o texto que foi digitado, então não grave senhas.

Notas e macros são arquivos locais simples em `~/.local/share/elo_combo/`.

## Configurações

Abra com o botão **⚙** na barra, "Settings" no menu da bandeja, "elo_combo settings" dito à barra, ou o comando
`elo_combo settings`.

<img src="images/settings-general.png" width="600" alt="Configurações, aba General (geral)">

A primeira aba tem:

- **Language** (idioma) do aplicativo.
- **Step limit** (limite de passos) para uma tarefa: 40, 80 (padrão), 150, 300 ou nenhum. Vale na hora, inclusive durante
  uma tarefa. Uma tarefa que atinge o limite pode ser retomada. O tempo de espera não conta. Com qualquer limite, uma
  tarefa termina após 5 respostas seguidas que não puderam ser executadas.
- **Thinking** (raciocínio, `effort`) e **standing instructions** (instruções permanentes) para o modelo, ambos a partir
  da próxima tarefa.
- **Screenshots** (capturas de tela) para o modelo: when needed (quando necessário, padrão), always (sempre) ou never
  (nunca), e o tamanho delas: 800, 1120 (padrão) ou 1568 pixels. Com "never", o modelo recebe apenas a lista de controles
  e o texto, portanto não consegue avaliar imagens nem ícones.
- Ações instantâneas, pausa quando você usa o mouse e inicialização junto com o sistema.

**Commands** (comandos) guarda as suas próprias frases: uma frase curta representa um pedido inteiro.
**Voice and shortcuts** (voz e atalhos) tem a leitura das respostas em voz alta, o momento em que o microfone desliga
e os atalhos globais. As permissões e o agendamento têm abas próprias. As demais opções estão em `config.json`.

**Appearance** tem a opacidade do fundo da barra (o texto continua totalmente visível) e **Keep the bar above all windows**. Desligada,
a barra é uma janela comum: outras podem cobri-la e ela aparece na barra de tarefas. Ela vem para a frente quando o agente pergunta algo.

As alterações esperam até você clicar em **Apply**; a janela avisa e mostra quando elas foram salvas. **Undo changes** as descarta. Só o
agendamento é salvo na hora.

### Leitura em voz alta

As respostas são lidas neste computador, sem tokens nem internet. Com o [Piper](https://github.com/OHF-Voice/piper1-gpl),
a voz soa natural; sem ele, é usado o `spd-say` do sistema. Enquanto uma resposta está sendo lida, **Silence** (silêncio)
na barra (ou `elo_combo quiet`) silencia essa resposta e a tarefa continua. **Read replies aloud** (ler respostas em voz
alta) no menu da bandeja desativa a leitura de vez. O elo_combo procura vozes do Piper aqui, `en_*` no aplicativo em
inglês e `pl_*` no aplicativo em polonês:

```sh
python3 -m venv ~/.local/share/piper-tts/venv
~/.local/share/piper-tts/venv/bin/pip install piper-tts
mkdir -p ~/.local/share/piper-tts/voices   # en_US-*.onnx e en_US-*.onnx.json de huggingface.co/rhasspy/piper-voices
```

### Ditado no aplicativo Claude

`Ctrl+Alt+M` funciona em qualquer janela: traz para a frente a última janela do Claude usada e pressiona a tecla de
ditado do próprio aplicativo, Ctrl+D. Pressione de novo para encerrar o ditado. Uma tarefa no desktop espera até você
enviar a mensagem com Enter ou sair dessa janela.

## Como mover a barra

Arraste a barra pelo **⠿** ou pelo fundo vazio dela. Clique em **⠿** para escolher um de seis lugares. O lugar é
memorizado (em relação à tela); a barra abre ali, na tela onde está o ponteiro. Perto da borda inferior, ela cresce para
cima. Quando o agente precisa clicar embaixo da barra, ela ainda pula para a borda oposta.

## Permissões de aplicativos

Antes que o modelo veja ou use um aplicativo, o elo_combo pergunta: não permitir, permitir para esta tarefa ou sempre.
Isso é verificado no código antes de cada olhada e cada ação, independentemente do que o modelo escreva. Altere em
Settings (menu da bandeja ou `elo_combo settings`):

<img src="images/settings-access.png" width="600" alt="Configurações, aba App access (acesso a aplicativos)">

- **Ask about every app** (perguntar sobre cada aplicativo, padrão). Os aplicativos liberados de forma permanente são
  listados e podem ser removidos. Terminais são recusados, a menos que você ative a opção de perguntar sobre eles.
- **Full access** (acesso total). Sem perguntas, inclusive para terminais. Também é uma caixa de seleção no menu da
  bandeja. Desativá-lo vale na hora, inclusive durante uma tarefa. Só pode ser ativado com um clique.

Você pode liberar aplicativos antes de uma tarefa: a lista mostra os aplicativos sobre os quais o agente já perguntou,
depois os abertos e depois todos os instalados. "Agent's permissions" (permissões do agente) no menu da bandeja, ou
"permissions" dito à barra, abre essa lista.

O agente não pode ampliar as próprias permissões. Um clique em um controle de permissão é ignorado quando vem junto com
a entrada do próprio agente, e permissões escritas em `config.json` sem passar pela janela de configurações são
descartadas na próxima inicialização. Um terminal é a exceção: com um, o agente pode fazer tudo o que você pode. O
KRunner conta como terminal.

Janelas de senha e autorização (polkit, KWallet, pinentry) e as janelas do próprio elo_combo são bloqueadas nos dois
modos. Seletores de arquivos e pedidos de compartilhamento de tela usam a mesma janela do sistema, então o elo_combo
pergunta sobre ela em toda tarefa. Frases instantâneas como "paste" são um comando seu e não geram perguntas. Um
aplicativo com terminal embutido (uma IDE, por exemplo) conta como um aplicativo normal.

## Agendamento

As macros agendadas rodam enquanto o elo_combo está em execução, após um aviso de 10 segundos (Esc duas vezes cancela).
Uma execução perdida por mais de 30 minutos é ignorada. Macros do desktop esperam até a tela ser desbloqueada.
Uma pergunta que ninguém responde em 5 minutos conta como "não". O agendamento fica em
`~/.config/elo_combo/schedule.json`.

## Navegador em segundo plano

Diga "in the background" (em segundo plano) antes de um pedido, ou pressione **Background** na barra, e a tarefa roda em
um navegador oculto separado (Brave, Chrome ou Chromium) enquanto você continua usando o computador. Uma tarefa no
desktop pode rodar ao mesmo tempo. O navegador é controlado por um pipe privado do DevTools e tem um perfil próprio em
`~/.local/share/elo_combo/browser`, portanto, no começo, ele não está logado em lugar nenhum. Para fazer login, escolha
"Task browser: show and sign in" (navegador de tarefas: mostrar e fazer login) no menu da bandeja, faça o login e feche
a janela. Nele, o agente não pode digitar em campos de senha, abrir arquivos locais nem baixar arquivos. Ele fecha após
10 minutos ocioso.

## Economia de tokens

- **Esperar não custa nada.** `wait change` compara pequenas imagens da janela uma vez por segundo, sem o modelo, até que
  algo tenha mudado e esteja parado de novo. Um cursor piscando é ignorado. Se enquanto isso você trabalhar em outra
  janela, o elo_combo volta à janela da tarefa para olhar quando esse tempo acabar.
  Um `wait` simples de 0,8 segundo ou mais também termina antes se a janela mudou e está parada de novo.
- **Você define o ritmo.** O controle deslizante "Check the screen every" (verificar a tela a cada) na barra é a maior
  espera antes de o modelo olhar de novo: de 2 a 120 segundos, 2 por padrão. Vale na hora, inclusive durante uma tarefa,
  e também por voz: "check every 20 seconds" (verificar a cada 20 segundos). Um intervalo curto é mais rápido, mas gasta
  mais tokens; um longo é adequado para trabalhos lentos, como gerar imagens. Se a tela mudar e se estabilizar antes, a
  espera termina antes. "auto" deixa o tempo a cargo do modelo. As macros mantêm as próprias esperas.
- **O modelo pode esperar mais por conta própria.** Quando inicia algo que leva minutos (um vídeo, uma exportação, um
  upload), ele usa `wait long 420` com a própria estimativa, até uma hora, e o controle deslizante não a encurta. Ele
  ainda olha antes se a tela mudar e se estabilizar. Mover o controle deslizante durante uma espera dessas passa a valer
  na hora.
- **Você pode encerrar uma espera.** Enquanto o agente espera, a barra mostra **Ready now**. Clique nele (ou diga "ready")
  quando o resultado estiver lá: o agente olha a tela imediatamente e continua.
- **Uma tela sem mudanças não é enviada duas vezes.** Quando a maior parte da lista é igual à da última olhada, o modelo
  recebe apenas o que é novo, mudou de lugar ou sumiu. Toda sexta lista é enviada inteira de novo. O navegador em segundo
  plano sempre envia listas inteiras.
- **Conversas longas são encurtadas.** Acima de 40.000 tokens, o modelo escreve notas curtas para si mesmo, e a tarefa
  continua em uma nova conversa com essas notas, a lista de passos e a tela atual. Altere o limite com `compact_tokens`
  em `config.json`.
- **Um novo pedido começa do zero**, com um breve registro das três últimas tarefas. Um pedido que se refere ao anterior
  ("now do the same...", "fix that") mantém a conversa por até 50 minutos.
- **As capturas de tela são reduzidas** para 1120 pixels (960 no navegador em segundo plano). O modelo pode pedir uma em
  tamanho completo.

## Como voltar a uma tarefa

O estado de uma tarefa é salvo após cada passo, então fechar o aplicativo, uma falha, uma reinicialização ou Esc duas
vezes não fazem você perdê-la. A barra então mostra "Unfinished task" (tarefa inacabada) com **Resume** (retomar) e
**Discard** (descartar); "resume" ou "continue the task" (continuar a tarefa) faz o mesmo. O agente volta à janela ou
página em que estava trabalhando, verifica o que já foi feito e continua. Os registros das três últimas tarefas também
são mantidos, então "continue" também funciona depois de uma tarefa que terminou.

Os arquivos ficam em `~/.local/share/elo_combo/tasks` (legíveis apenas por você) e são ignorados após 3 dias.
"New conversation" (nova conversa) no menu da bandeja os apaga.

## Histórico

"History" (histórico) no menu da bandeja, "show history", **All conversations** (todas as conversas) no histórico da barra
ou `elo_combo history` abre todas as tarefas anteriores: o que você pediu, as respostas, as perguntas e, se você quiser,
os passos. Você pode pesquisar, copiar e mover entradas individuais para a lixeira. "New conversation" não o apaga.

O agente também pode consultá-lo: ele usa `history "words"` quando você se refere a algo de antes. Somente os trechos
correspondentes são enviados ao modelo. Os arquivos ficam em `~/.local/share/elo_combo/history`, legíveis apenas por
você. Eles contêm o texto que o agente digitou.

## A pasta do agente

O agente guarda arquivos em `elo_combo` na sua pasta de documentos (por exemplo `~/Documents/elo_combo`; altere com
`files_dir`). Se essa pasta for um checkout deste projeto, `elo_combo-files` é usada no lugar.
Abra-a com "Agent's files" (arquivos do agente) no menu da bandeja, "show the agent's files" ou `elo_combo files`.

Os nomes das pastas são em polonês nos dois idiomas do aplicativo.

| Pasta | O que o agente coloca ali |
| --- | --- |
| `dla-agenta` (para o agente) | nada: esta é para os seus arquivos |
| `dokumenty` (documentos) | resultados prontos para você: pesquisas, comparações, textos mais longos |
| `zadania` (tarefas) | dados de trabalho de tarefas mais longas, uma subpasta para cada |
| `skrypty` (scripts) | scripts que ele pode usar de novo |
| `wiedza` (conhecimento) | lições curtas sobre sites e aplicativos |

- **Arquivos seus.** Coloque-os em `dla-agenta` e diga, por exemplo, "I gave you a file, summarize it" (eu te dei um
  arquivo, resuma-o). O agente recebe a lista desses arquivos a cada pedido (inclusive um adicionado durante uma tarefa)
  e apenas os lê. Ele entende texto, PDF (`pdftotext`), Word, Excel, PowerPoint, OpenDocument e imagens. Copie os arquivos
  para lá: links não são seguidos.
- **Menos tokens.** Os dados vão para um arquivo em lotes, em vez de ficarem na conversa. O agente pesquisa nos arquivos
  as linhas de que precisa, e um script pode contar ou ordenar uma lista longa sem que o modelo a leia. No navegador em
  segundo plano, ele pode salvar o texto de uma página inteira sem lê-lo. Ler um arquivo não envia a tela de novo.
- **Ele aprende.** As lições cujo nome de arquivo corresponde ao pedido, à janela ou à página são entregues ao modelo no
  início de uma tarefa, com no máximo 3000 caracteres. Você pode editá-las ou apagá-las.
- **Limites.** O agente só pode indicar caminhos dentro dessa pasta e não pode apagar nada. Versões antigas dos arquivos
  que ele substitui são mantidas em `.wersje` (versões); apague-as você mesmo se ocuparem espaço. O conteúdo que ele lê
  vai para o modelo.
- **Scripts** (`.py`, `.sh`) rodam sem perguntar, mas em um sandbox (`bubblewrap`): esta pasta somente para leitura, sem
  rede, nenhum dos seus outros arquivos, no máximo 60 segundos. Sem o `bubblewrap`, eles não rodam.

## Pausa e compartilhamento do mouse

- **Pause** (pausar) na barra, `Ctrl+Alt+P`, "pause" ou `elo_combo pause` segura a tarefa antes do próximo passo.
  **Continue** (continuar), ou "continue", segue do mesmo ponto: o processo do modelo e a conversa dele continuam
  abertos.
- **Ditar também segura a tarefa**, desde o Ctrl duplo até o seu texto ser transcrito. O agente recebe o texto antes do
  próximo passo e descarta os passos que havia planejado sem ele. Esc, ou uma gravação sem fala, deixa a tarefa seguir.
  Se o microfone desligar sozinho, a tarefa espera até você pressionar Enter ou **Continue**.
- **Quando você mexe o mouse, usa o touchpad ou digita**, uma tarefa no desktop espera até você ficar 3 segundos
  (`quiet_s`) sem mexer neles, então traz a janela dela de volta e continua. O menu da bandeja desativa isso. A entrada
  do próprio agente é diferenciada porque vem do dispositivo virtual do ydotool. Tarefas no navegador em segundo plano
  não esperam.
- **Enquanto isso, ele continua pensando.** Ele olha a janela da tarefa e planeja o próximo passo, para que o passo esteja
  pronto quando você parar. Isso também funciona enquanto você usa outra janela, a menos que a janela da tarefa esteja
  minimizada.
- **Imagens de uma janela coberta** precisam de uma permissão do KWin. O `install.sh` a concede a uma cópia separada do
  interpretador Python, `~/.local/share/elo_combo/bin/elo_combo-capture`. O elo_combo a usa apenas para a janela da tarefa
  e somente se você tiver liberado esse aplicativo, mas qualquer programa rodando com o seu usuário também poderia iniciar
  essa cópia. Para desativar isso, remova a cópia: o agente então espera até a janela da tarefa estar na frente.
- Se a janela da tarefa estiver igual a antes, o passo planejado é executado. Se você rolou ou mudou algo, o modelo
  primeiro olha a tela de novo, na mesma conversa. Um passo que já está em execução não é cortado ao meio.

## Se algo quebrar

Os controles são lidos via AT-SPI em um processo auxiliar separado (`a11y.py`). Se ele falhar ou o barramento de
acessibilidade desaparecer, o aplicativo continua rodando e lê a janela com OCR; a próxima olhada inicia um novo
auxiliar. Uma falha do próprio aplicativo grava um stack trace no stderr, e a tarefa pode ser retomada. Para manter um
log, inicie o aplicativo com `elo_combo 2>> ~/.local/state/elo_combo.log`. O log contém partes dos seus pedidos e da
tela.

## Como parar uma tarefa

Pressione Esc duas vezes em menos de um segundo em qualquer janela (`"double_esc": false` desativa isso), clique em Stop
ou execute `elo_combo stop`. Isso e o Ctrl duplo leem o teclado via evdev, então o usuário precisa estar no grupo
`input`.

## Modelos

Além do Claude, o menu de modelos lista os modelos do Codex (precisa da CLI `codex` com login feito pelo ChatGPT) e os
modelos instalados em um Ollama local. O Codex roda através de `codex app-server` com as ferramentas dele desligadas; o
conteúdo da janela e as capturas de tela vão para a OpenAI. Com o Ollama, nada sai do computador.

O menu mostra todos os modelos do Claude que a sua conta oferece na CLI `claude`, com os mais antigos em um submenu. Nomes longos são
encurtados na barra; passe o mouse sobre o nome para vê-lo inteiro.

## Janelas sem controles

O Firefox lista tudo de que o agente precisa sem uma captura de tela: controles, campos, imagens e o texto da parte
visível da página. É o melhor navegador para tarefas no desktop; os baseados em Chromium são lidos a partir de uma imagem.

Aplicativos baseados em Chromium (Brave, Chrome, Electron) não expõem controles via AT-SPI, a menos que sejam iniciados
com `--force-renderer-accessibility`. Quando uma janela lista menos de 8 controles, o texto dela é lido com o Tesseract,
no idioma do aplicativo quando os dados desse idioma estão instalados, e oferecido como elementos clicáveis. Isso leva
cerca de 1 s por olhada e não capta ícones nem campos vazios, para os quais o modelo pede uma captura de tela.
`"ocr": false` desativa isso.

## Uso de tokens

A barra mostra os tokens usados pela tarefa atual e hoje (entrada nova + saída, com as leituras de cache à parte). Passe
o mouse sobre ela para ver o detalhamento por modelo e uma estimativa pelos preços de tabela da API. Os totais diários
são guardados em `~/.local/state/elo_combo-usage.json`.

Os dois anéis na barra mostram quanto do seu plano do Claude ou do Codex já foi usado: o externo para o limite de 5 horas, o interno
para a semana. Eles ficam amarelos em 75% e vermelhos em 90%. Passe o mouse sobre eles para ver quando os limites são renovados e clique
para atualizar. Os números vêm das CLIs `claude` e `codex` e não gastam tokens. Com uma chave de API ou um modelo local não há anéis.

## Como contribuir

Execute `git config core.hooksPath .githooks` uma vez depois de clonar. Assim, commits que contêm chaves, senhas, o seu
e-mail global do git ou caminhos da sua pasta pessoal são barrados. Veja `.githooks/check.py` para os detalhes e para
adicionar as suas próprias palavras privadas.

## Comparação com o original do macOS

Esta é uma reescrita em Python da ideia por trás do [Hyperglide](https://github.com/Szewowsky/Hyperglide), um aplicativo
para macOS em Swift. Ela mantém a linguagem de ações e a forma como o Claude Code é usado. As partes que só existem no
macOS foram substituídas:

| Hyperglide para macOS | elo_combo |
| --- | --- |
| Barra de comandos em AppKit/SwiftUI | Barra sem moldura em PyQt6, posicionada e mantida no topo por um script do KWin |
| Accessibility API (leitura de controles) | AT-SPI (`gi.repository.Atspi`) |
| Cliques e digitação via CGEvent | Primeiro ações do AT-SPI, depois `ydotool` (uinput); texto não ASCII via `wl-copy` + colar |
| Lista de janelas, foco, posição do ponteiro | Scripts KWin de execução única que respondem via D-Bus |
| ScreenCaptureKit | `spectacle` (janela ativa, sem decorações), ScreenShot2 do KWin para uma janela coberta |
| `claude -p --input-format stream-json` | As mesmas flags, os comandos rodam enquanto a resposta é transmitida |
| Atalho global | KGlobalAccel via D-Bus, padrão `Ctrl+Alt+H` |
| Voz (Parakeet, Apple Speech) | Toque duplo em Ctrl: grava o microfone com `pw-record`, transcreve com `handy --transcribe-file` (o modelo local do Handy) e envia o texto. Toque em Ctrl uma vez para parar, Esc cancela. O microfone desliga sozinho após 2 minutos de silêncio (`dictation_silence_s`) ou 10 minutos no total (`dictation_max_s`); o texto então espera na barra pelo Enter |

Não portados: desenhos na tela (`arrow`, `box`, ... viram texto), a verificação independente do modelo para os botões
Send e Delete, a conversa contínua, o OpenCode e os provedores com chave de API.

## Licença

MIT, veja [LICENSE](../LICENSE). Baseado no [Hyperglide](https://github.com/Szewowsky/Hyperglide) para macOS,
que é baseado no [Glide](https://github.com/kendrekaran/glide). Ambos estão sob a licença MIT.
