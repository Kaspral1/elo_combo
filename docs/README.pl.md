# elo_combo

[English](../README.md) · **Polski** · [Deutsch](README.de.md) · [Español](README.es.md) ·
[Français](README.fr.md) · [Português (Brasil)](README.pt-BR.md) · [简体中文](README.zh-CN.md) ·
[日本語](README.ja.md)

Powiedz lub napisz swojemu pulpitowi w Linuksie, co ma zrobić, a model AI wykona to za pomocą Twojej myszy, klawiatury
i okien. Dla KDE Plasma 6 na Waylandzie. Działa z Claude, Codex albo lokalnym modelem w Ollama. Interfejs jest
po angielsku i po polsku.

<img src="images/bar-question.png" width="700" alt="Pasek w trakcie zadania (zrzut po angielsku): elo_combo pyta, czy może użyć Firefoksa">

<img src="images/bar-reply.png" width="700" alt="Pasek po zadaniu, z odpowiedzią (zrzut po angielsku)">

## Jak to działa

1. **Prosisz.** Naciśnij `Ctrl+Alt+H` i wpisz polecenie albo naciśnij dwa razy Ctrl i je powiedz.
2. **Model patrzy.** Aplikacja spisuje przyciski, pola i tekst aktywnego okna. Jeśli okno ich nie udostępnia, odczytuje
   tekst z obrazu. Model może też poprosić o zrzut ekranu.
3. **Model odpowiada krótkimi komendami**, takimi jak `click #12` albo `type "hello"`. Są wykonywane, gdy odpowiedź
   jeszcze napływa.
4. **Model patrzy ponownie** i działa dalej, aż skończy zadanie. W każdej chwili możesz coś dodać do polecenia,
   wstrzymać zadanie albo je zatrzymać.

Zadanie może też działać w osobnej, ukrytej przeglądarce, a Ty w tym czasie pracujesz dalej. Proste polecenia, takie
jak „nowa karta”, są wykonywane bez modelu.

**Zanim zaczniesz:**

- Aplikacja pyta, zanim model zobaczy jakiś program lub go użyje, i sprawdza to w kodzie. Program możesz dopuścić
  na stałe.
- Model ma polecenie, żeby pytać, zanim coś wyśle, kupi lub usunie. Kod tego nie wymusza, więc pilnuj ważnych zadań.
- Zawartość okna, a także zrzuty ekranu, jeśli są używane, trafiają do dostawcy modelu: do Anthropic w przypadku
  Claude, do OpenAI w przypadku Codex. Z Ollama zostają na Twoim komputerze.

## Wymagania

KDE Plasma 6 na Waylandzie, `python3-pyqt6`, `python3-gi`, `gir1.2-atspi-2.0`, `python3-evdev`, `ydotool` z
uruchomionym `ydotoold` i prawem zapisu do `/dev/uinput`, `spectacle`, `wl-clipboard`, `qdbus6`, `busctl` oraz Claude
Code CLI (`claude`) z zalogowanym kontem. Python 3.11 lub nowszy.

Opcjonalnie:

- `tesseract-ocr`, a dla języka polskiego `tesseract-ocr-pol`: okna bez kontrolek
- `pw-record` (`pipewire-bin`) i [Handy](https://github.com/cjpais/Handy): dyktowanie
- Brave, Chrome lub Chromium: przeglądarka w tle
- `bubblewrap`: skrypty agenta
- `pdftotext` (`poppler-utils`): czytanie plików PDF
- Piper lub `spd-say`: czytanie odpowiedzi na głos

## Instalacja

```sh
git clone https://github.com/Kaspral1/elo_combo.git
cd elo_combo
./install.sh
elo_combo          # uruchamia aplikację w zasobniku systemowym
elo_combo toggle   # pokazuje lub chowa pasek (skrót Ctrl+Alt+H)
elo_combo history  # otwiera historię wszystkich zadań
elo_combo files    # otwiera folder agenta
elo_combo notes    # otwiera okno notatek
elo_combo settings # uprawnienia i harmonogram
```

`install.sh` tworzy dowiązanie `~/.local/bin/elo_combo`, dodaje wpis w menu i wpis autostartu oraz włącza usługę
użytkownika `ydotool`. Przy pierwszym uruchomieniu aplikacja ustawia wirtualnej myszy ydotoold płaski profil
przyspieszenia, dzięki czemu ruchy względne są odwzorowane 1:1.

Ustawienia są w pliku `~/.config/elo_combo/config.json` (`model`, `effort`, `max_steps`, `bar_pos`,
`custom_instructions`, `shortcut`, `language`).

### Język

Aplikacja używa języka systemu: polskiego w polskim systemie, angielskiego w każdym innym. Możesz sam wybrać język
w **⚙** > **Język (Language)**; zmiana zadziała po ponownym uruchomieniu aplikacji. Proste frazy opisane niżej są
zawsze rozumiane w obu językach. Polecenia dla modelu mogą być w dowolnym języku, który on zna. Dyktowanie zależy od
języków obsługiwanych przez Twój model w Handy.

### Aktualizacja z hyperglide-linux

Tak wcześniej nazywał się ten projekt. Sklonuj to repozytorium jeszcze raz i uruchom `./install.sh`. Skrypt zamknie
starą aplikację, przeniesie jej ustawienia, uprawnienia, historię i pozostałe dane oraz folder agenta pod nowe nazwy,
a także usunie stare polecenie, wpisy w menu i autostarcie, skróty i program pomocniczy do przechwytywania obrazu.
Jeśli nowy folder już istnieje, stary zostaje na miejscu, a skrypt o tym informuje.

## Bez modelu

Te polecenia są wykonywane na komputerze i nie zużywają tokenów. Frazy można wpisać albo podyktować. Frazy angielskie
znajdziesz w [angielskim README](../README.md), a polskie działają zarówno z polskimi znakami, jak i bez nich.

| Powiedz | Co się stanie |
| --- | --- |
| „nowa karta”, „odśwież”, „wstecz” | Skróty przeglądarki, tylko gdy przeglądarka jest na wierzchu |
| „przewiń w dół”, „jeszcze raz” | Przewija aktywne okno; powtórzenie w ciągu 30 s |
| „cofnij”, „kopiuj”, „wklej” | Ctrl+Z, C, V; w terminalach zostawiane modelowi |
| „otwórz Dolphin”, „otwórz wikipedia.org” | Przełącza na aplikację o dokładnie takiej nazwie lub ją uruchamia; otwiera stronę |
| „zapisz notatkę. Tekst” | Zapisuje notatkę tekstową |
| „zapisz to”, „zapisz to z notatką. Opis” | Zapisuje zrzut monitora, na którym jest wskaźnik myszy |
| „zapisz zaznaczenie”, „zapisz schowek” | Zapisuje zaznaczony lub skopiowany tekst albo obraz (nigdy haseł) |
| „pokaż notatki”, „skopiuj ostatnią notatkę” | Otwiera okno notatek; kopiuje najnowszą notatkę |
| „zapisz makro NAZWA” | Zapisuje ostatnie ukończone zadanie |
| „NAZWA” lub „uruchom makro NAZWA” | Odtwarza je |
| „pokaż makra”, „usuń makro NAZWA” | Wyświetla listę makr; przenosi makro do `macros/usuniete` |
| „uruchamiaj makro NAZWA codziennie o 8:00” | Dodaje do harmonogramu; także „w dni robocze”, „w poniedziałki i środy”, „o 20:00” |
| „nie uruchamiaj makra NAZWA”, „pokaż harmonogram” | Usuwa z harmonogramu; otwiera harmonogram |
| „odwołaj pełny dostęp”, „ustawienia dostępu” | Wraca do pytania o zgodę; otwiera ustawienia |

Wszystko inne trafia do modelu. Akcje natychmiastowe wyłączysz ustawieniem `"instant_commands": false`.

Makro odtwarza nagrane kroki i ponownie odnajduje przyciski po ich roli i nazwie. Kliknięcia w punkty o podanych
współrzędnych są odtwarzane tylko w oknie tej samej aplikacji i o tym samym rozmiarze. Jeśli któregoś kroku nie da się
wykonać, zadanie kończy model. Jeśli nagrane zadanie zakończyło się odpowiedzią, makro nie odtwarza
kroków: za każdym razem wykonuje je od nowa model.
O potwierdzenia aplikacja prosi przy każdym uruchomieniu. Makra przechowują wpisany tekst, więc nie nagrywaj haseł.

Notatki i makra to zwykłe pliki lokalne w `~/.local/share/elo_combo/`.

## Ustawienia

Otworzysz je przyciskiem **⚙** na pasku, pozycją „Ustawienia” w menu w zasobniku, mówiąc do paska „ustawienia elo_combo”
albo poleceniem `elo_combo settings`.

<img src="images/settings-general.png" width="600" alt="Ustawienia, karta ogólna (zrzut po angielsku)">

Na pierwszej karcie, **Ogólne**, są:

- **Język (Language)** aplikacji.
- **Limit kroków w zadaniu**: 40, 80 (domyślnie), 150, 300 albo bez ograniczeń. Działa od razu, także w trakcie
  zadania. Zadanie, które dojdzie do limitu, można wznowić. Czekanie się nie liczy. Przy każdym ustawieniu limitu
  zadanie kończy się po 5 kolejnych odpowiedziach, których nie dało się wykonać.
- **Myślenie modelu** (`effort`) i **stałe wskazówki** dla modelu, jedno i drugie od następnego zadania.
- **Zrzuty ekranu dla modelu**: gdy są potrzebne (domyślnie), zawsze albo nigdy, oraz ich rozmiar: 800, 1120
  (domyślnie) lub 1568 pikseli. Przy ustawieniu „Nigdy” model dostaje tylko listę kontrolek i tekst, więc nie oceni
  obrazków ani ikon.
- Akcje natychmiastowe, wstrzymywanie, gdy używasz myszy, i uruchamianie razem z systemem.

Karta **Komendy** zawiera Twoje własne frazy: krótka zastępuje całe polecenie. Na karcie **Głos i skróty** są czytanie
odpowiedzi na głos, czas do wyłączenia mikrofonu i skróty globalne. Uprawnienia i harmonogram mają osobne karty. Pozostałe
opcje są w `config.json`.

Karta **Wygląd** ma krycie tła paska (tekst zostaje w pełni widoczny) i opcję **Pasek zawsze na wierzchu**. Po jej wyłączeniu
pasek jest zwykłym oknem: inne okna mogą go zasłonić i widać go na pasku zadań. Wychodzi na wierzch, gdy agent o coś pyta.

Zmiany czekają, aż klikniesz **Zastosuj**; okno o tym mówi i pokazuje, kiedy są zapisane. **Cofnij zmiany** je odrzuca. Od razu
zapisuje się tylko harmonogram.

### Czytanie na głos

Odpowiedzi są czytane na tym komputerze, bez tokenów i bez internetu. Z [Piperem](https://github.com/OHF-Voice/piper1-gpl)
głos brzmi naturalnie; bez niego używany jest systemowy `spd-say`. Podczas czytania przycisk **Ucisz** na pasku (lub
`elo_combo quiet`) wycisza tę odpowiedź, a zadanie trwa dalej. Opcja **Czytaj odpowiedzi na głos** w menu w zasobniku
wyłącza czytanie na stałe. elo_combo szuka głosów Pipera w tym miejscu, `en_*` w angielskiej wersji aplikacji i `pl_*`
w polskiej:

```sh
python3 -m venv ~/.local/share/piper-tts/venv
~/.local/share/piper-tts/venv/bin/pip install piper-tts
mkdir -p ~/.local/share/piper-tts/voices   # pl_PL-*.onnx i pl_PL-*.onnx.json z huggingface.co/rhasspy/piper-voices
```

### Dyktowanie w aplikacji Claude

`Ctrl+Alt+M` działa w każdym oknie: przywołuje ostatnio używane okno Claude i naciska jego własny skrót dyktowania,
Ctrl+D. Naciśnij ponownie, żeby zakończyć dyktowanie. Zadanie na pulpicie czeka, aż wyślesz wiadomość Enterem albo
opuścisz to okno.

## Przesuwanie paska

Przeciągaj pasek za **⠿** lub za jego puste tło. Kliknij **⠿**, żeby wybrać jedno z sześciu miejsc. Miejsce jest
zapamiętywane (względem ekranu); pasek otwiera się w nim na tym ekranie, na którym jest wskaźnik. Przy dolnej krawędzi
pasek rośnie w górę. Gdy agent musi kliknąć pod paskiem, pasek i tak przeskakuje do przeciwnej krawędzi.

## Uprawnienia aplikacji

Zanim model zobaczy aplikację lub jej użyje, elo_combo pyta o zgodę. Możesz odmówić, zgodzić się tylko w tym zadaniu
albo na stałe. Jest to
sprawdzane w kodzie przed każdym spojrzeniem i każdą akcją, niezależnie od tego, co napisze model. Zmienisz to
w Ustawieniach (menu w zasobniku lub `elo_combo settings`):

<img src="images/settings-access.png" width="600" alt="Ustawienia, karta dostępu do aplikacji (zrzut po angielsku)">

- **Pytaj o każdą aplikację** (domyślnie). Aplikacje dozwolone na stałe są wypisane na liście i można je usunąć.
  Terminale są odrzucane, chyba że włączysz pytanie również o nie.
- **Pełny dostęp**. Bez pytań, także w terminalach. Jest to też pole wyboru w menu w zasobniku. Wyłączenie działa od
  razu, także w trakcie zadania. Włączyć można go tylko kliknięciem.

Aplikacje możesz dopuścić przed zadaniem: na liście są najpierw te, o które agent już pytał, potem otwarte, a na końcu
wszystkie zainstalowane. Otwiera ją pozycja „Uprawnienia agenta” w menu w zasobniku albo słowo „uprawnienia”
powiedziane do paska.

Agent nie może sam rozszerzyć swoich uprawnień. Kliknięcie kontrolki uprawnień jest ignorowane, gdy w tej samej chwili klikał lub pisał agent, a uprawnienia wpisane do `config.json` z pominięciem okna ustawień są odrzucane przy
następnym uruchomieniu. Wyjątkiem jest terminal: mając go, agent może zrobić wszystko to, co Ty. KRunner liczy się
jako terminal.

Okna haseł i autoryzacji (polkit, KWallet, pinentry) oraz własne okna elo_combo są zablokowane w obu trybach. Okna
wyboru plików i udostępniania ekranu należą do jednego wspólnego okna systemowego, więc elo_combo pyta o nie w każdym
zadaniu. Frazy natychmiastowe, takie jak „wklej”, są Twoim własnym poleceniem i aplikacja o nie nie pyta. Aplikacja
z wbudowanym terminalem (na przykład IDE) liczy się jako zwykła aplikacja.

## Harmonogram

Zaplanowane makra uruchamiają się, gdy działa elo_combo, po 10 sekundach od zapowiedzi (dwa razy Esc anuluje).
Uruchomienie spóźnione o ponad 30 minut jest pomijane. Makra pulpitu czekają na odblokowanie ekranu. Pytanie, na które
nikt nie odpowie przez 5 minut, liczy się jako „nie”. Harmonogram jest w pliku `~/.config/elo_combo/schedule.json`.

## Przeglądarka w tle

Powiedz „w tle” przed poleceniem albo naciśnij **W tle** na pasku, a zadanie zostanie wykonane w osobnej, ukrytej
przeglądarce (Brave, Chrome lub Chromium), podczas gdy Ty dalej korzystasz z komputera. Zadanie na pulpicie może
działać w tym samym czasie. Przeglądarka jest sterowana przez prywatny potok DevTools i ma własny profil w
`~/.local/share/elo_combo/browser`, więc na początku nie jest nigdzie zalogowana. Żeby się zalogować, wybierz
„Przeglądarka zadań: pokaż i zaloguj” w menu w zasobniku, zaloguj się i zamknij okno. Agent nie może tam wpisywać
niczego w pola haseł, otwierać plików lokalnych ani pobierać plików. Przeglądarka zamyka się po 10 minutach
bezczynności.

## Oszczędzanie tokenów

- **Czekanie nic nie kosztuje.** `wait change` porównuje raz na sekundę małe obrazy okna, bez udziału modelu, aż coś
  się zmieni i znów znieruchomieje. Migający kursor jest ignorowany. Jeśli w tym czasie pracujesz w innym oknie,
  elo_combo po upływie tego czasu wraca do okna zadania, żeby na nie spojrzeć.
  Zwykłe `wait` od 0,8 sekundy też kończy się wcześniej, gdy okno się zmieniło i znów jest nieruchome.
- **Ty nadajesz tempo.** Suwak „Sprawdzaj ekran co” na pasku to najdłuższy czas czekania, zanim model spojrzy
  ponownie: od 2 do 120 sekund, domyślnie 2. Działa od razu, także w trakcie zadania, oraz głosem: „sprawdzaj co 20
  sekund”. Krótszy czas to szybsza praca, ale więcej tokenów; dłuższy pasuje do powolnych prac, takich jak generowanie
  obrazów. Jeśli ekran zmieni się i uspokoi wcześniej, czekanie kończy się wcześniej. Ustawienie „auto” zostawia
  wybór czasu modelowi. Makra zachowują własne czasy czekania.
- **Model sam potrafi czekać dłużej.** Gdy uruchamia coś, co trwa minuty (film, eksport, wysyłanie pliku), używa
  `wait long 420` z własnym oszacowaniem, maksymalnie godzinę, a suwak tego nie skraca. Mimo to spojrzy wcześniej,
  jeśli ekran zmieni się i uspokoi. Ruszenie suwaka w trakcie takiego czekania od razu przejmuje kontrolę.
- **Możesz zakończyć czekanie.** Gdy agent czeka, na pasku widać przycisk **Już gotowe**. Kliknij go (albo powiedz
  „już gotowe”), gdy wynik się pojawi: agent od razu spojrzy na ekran i ruszy dalej.
- **Niezmieniony ekran nie jest wysyłany dwa razy.** Gdy większość listy jest taka sama jak przy ostatnim spojrzeniu,
  model dostaje tylko to, co nowe, przesunięte lub usunięte. Co szósta lista jest znów wysyłana w całości. Przeglądarka
  w tle zawsze wysyła całe listy.
- **Długie rozmowy są skracane.** Powyżej 40 000 tokenów model pisze dla siebie krótkie notatki, a zadanie toczy się
  dalej w nowej rozmowie z tymi notatkami, listą kroków i aktualnym ekranem. Próg zmienisz ustawieniem
  `compact_tokens` w `config.json`.
- **Nowe polecenie zaczyna od zera**, z krótkim zapisem trzech ostatnich zadań. Polecenie, które nawiązuje do
  poprzedniego („teraz zrób to samo...”, „popraw to”), zachowuje rozmowę przez maksymalnie 50 minut.
- **Zrzuty ekranu są zmniejszane** do 1120 pikseli (960 w przeglądarce w tle). Model może poprosić o zrzut w pełnym
  rozmiarze.

## Powrót do zadania

Stan zadania jest zapisywany po każdym kroku, więc zamknięcie aplikacji, awaria, restart czy dwukrotne Esc go nie
kasują. Pasek pokazuje wtedy „Niedokończone zadanie” z przyciskami **Wznów** i **Odrzuć**; to samo daje „wznów” lub
„kontynuuj zadanie”. Agent wraca do okna lub strony, na której pracował, sprawdza, co już jest zrobione, i działa
dalej. Przechowywane są też zapisy trzech ostatnich zadań, więc „kontynuuj” działa również po zadaniu, które się
zakończyło.

Pliki są w `~/.local/share/elo_combo/tasks` (tylko Ty możesz je czytać) i po 3 dniach są pomijane. Czyści je pozycja
„Nowa rozmowa” w menu w zasobniku.

## Historia

Pozycja „Historia rozmów” w menu w zasobniku, fraza „pokaż historię”, przycisk **Wszystkie rozmowy** w historii na
pasku albo `elo_combo history` otwierają wszystkie dawne zadania: Twoje polecenia, odpowiedzi, pytania i na życzenie
kroki. Możesz wyszukiwać, kopiować i przenosić pojedyncze wpisy do kosza. „Nowa rozmowa” nie czyści historii.

Agent też może do niej zajrzeć: używa `history "words"`, gdy nawiązujesz do czegoś z przeszłości. Do modelu trafiają
tylko pasujące fragmenty. Pliki są w `~/.local/share/elo_combo/history` i tylko Ty możesz je czytać. Zawierają tekst,
który wpisywał agent.

## Folder agenta

Agent trzyma pliki w folderze `elo_combo` w Twoim folderze dokumentów (na przykład `~/Documents/elo_combo`; zmienisz
to ustawieniem `files_dir`). Jeśli ten folder jest lokalną kopią repozytorium tego projektu, używany jest
`elo_combo-files`. Otworzysz go pozycją „Pliki agenta” w menu w zasobniku, frazą „pokaż pliki agenta” albo poleceniem
`elo_combo files`.

Nazwy folderów są polskie w obu wersjach językowych aplikacji.

| Folder | Co agent tam zapisuje |
| --- | --- |
| `dla-agenta` | nic: ten folder jest na Twoje pliki |
| `dokumenty` | gotowe wyniki dla Ciebie: analizy, porównania, dłuższe teksty |
| `zadania` | dane robocze dłuższych zadań, każde w osobnym podfolderze |
| `skrypty` | skrypty, których może użyć ponownie |
| `wiedza` | krótkie wnioski o stronach i aplikacjach |

- **Pliki od Ciebie.** Wrzuć je do `dla-agenta` i powiedz na przykład „dałem ci plik, streść go”. Agent dostaje listę
  tych plików z każdym poleceniem (także z tym dodanym w trakcie zadania) i tylko je czyta. Rozumie tekst, PDF
  (`pdftotext`), Word, Excel, PowerPoint, OpenDocument i obrazy. Pliki trzeba tam skopiować: agent nie podąża za
  dowiązaniami.
- **Mniej tokenów.** Dane trafiają partiami do pliku, zamiast zostawać w rozmowie. Agent wyszukuje w plikach potrzebne
  wiersze, a skrypt może policzyć lub posortować długą listę bez czytania jej przez model. W przeglądarce w tle agent
  może zapisać tekst całej strony, nie czytając go. Odczytanie pliku nie powoduje ponownego wysłania ekranu.
- **Uczy się.** Wnioski, których nazwa pliku pasuje do polecenia, okna lub strony, model dostaje na początku zadania,
  maksymalnie 3000 znaków. Możesz je edytować lub usuwać.
- **Ograniczenia.** Agent może wskazywać tylko ścieżki wewnątrz tego folderu i nie może niczego usuwać. Starsze wersje
  zastępowanych plików są przechowywane w `.wersje`; usuń je samodzielnie, jeśli zajmują miejsce. Odczytana przez
  agenta zawartość trafia do modelu.
- **Skrypty** (`.py`, `.sh`) uruchamiają się bez pytania, ale w piaskownicy (`bubblewrap`): ten folder tylko do
  odczytu, brak sieci, żadnych innych Twoich plików, najwyżej 60 sekund. Bez `bubblewrap` się nie uruchamiają.

## Wstrzymywanie i dzielenie się myszą

- Przycisk **Pauza** na pasku, `Ctrl+Alt+P`, fraza „pauza” lub `elo_combo pause` wstrzymują zadanie przed następnym
  krokiem. **Dalej** (lub „dalej”) rusza od tego samego miejsca: proces modelu i jego rozmowa pozostają otwarte.
- **Dyktowanie też wstrzymuje zadanie**, od dwukrotnego Ctrl do chwili przepisania Twojej wypowiedzi na tekst. Agent
  dostaje tekst przed następnym krokiem i porzuca kroki zaplanowane bez niego. Esc albo nagranie bez mowy pozwala mu
  działać dalej. Jeśli mikrofon wyłączył się sam, zadanie czeka, aż naciśniesz Enter lub **Dalej**.
- **Gdy ruszasz myszą, używasz touchpada lub piszesz**, zadanie na pulpicie czeka, aż zostawisz je w spokoju na
  3 sekundy (`quiet_s`), po czym przywraca swoje okno i działa dalej. Można to wyłączyć w menu w zasobniku. Ruchy i klawisze agenta da się odróżnić, bo pochodzą z wirtualnego urządzenia ydotool. Zadania w przeglądarce w tle nie czekają.
- **W tym czasie agent dalej myśli.** Patrzy na okno zadania i planuje następny krok, więc jest on gotowy, gdy
  przestaniesz. Działa to też wtedy, gdy używasz innego okna, o ile okno zadania nie jest zminimalizowane.
- **Obrazy zasłoniętego okna** wymagają uprawnienia KWin. `install.sh` przyznaje je osobnej kopii interpretera
  Pythona, `~/.local/share/elo_combo/bin/elo_combo-capture`. elo_combo używa jej tylko do okna zadania i tylko wtedy,
  gdy zezwolisz na tę aplikację, ale tę kopię mógłby też uruchomić dowolny program działający na Twoim koncie. Żeby to
  wyłączyć, usuń kopię: agent będzie wtedy czekał, aż okno zadania znajdzie się na wierzchu.
- Jeśli okno zadania wygląda tak samo jak przedtem, zaplanowany krok zostaje wykonany. Jeśli coś przewiniesz lub
  zmienisz, model najpierw ponownie obejrzy ekran, w tej samej rozmowie. Rozpoczęty krok nie jest przerywany w połowie.

## Gdy coś się zepsuje

Kontrolki są odczytywane przez AT-SPI w osobnym procesie pomocniczym (`a11y.py`). Jeśli ulegnie on awarii albo
zniknie magistrala dostępności, aplikacja działa dalej i odczytuje okno przez OCR; przy następnym spojrzeniu
uruchamiany jest nowy proces pomocniczy. Awaria samej aplikacji zapisuje ślad stosu na stderr, a zadanie można wznowić.
Żeby zachować log, uruchom aplikację poleceniem `elo_combo 2>> ~/.local/state/elo_combo.log`. Log zawiera fragmenty
Twoich poleceń i zawartości ekranu.

## Zatrzymywanie zadania

Naciśnij dwa razy Esc w ciągu sekundy w dowolnym oknie (`"double_esc": false` to wyłącza), kliknij Stop albo uruchom
`elo_combo stop`. Ta funkcja i dwukrotny Ctrl odczytują klawiaturę przez evdev, więc użytkownik musi należeć do grupy
`input`.

## Modele

Oprócz Claude w menu modeli są modele Codex (potrzebne jest narzędzie `codex` z kontem zalogowanym przez ChatGPT) oraz
modele zainstalowane w lokalnej Ollama. Codex działa przez `codex app-server` z wyłączonymi narzędziami; zawartość
okna i zrzuty ekranu trafiają do OpenAI. Z Ollama nic nie opuszcza komputera.

Menu pokazuje wszystkie modele Claude, które Twoje konto ma w `claude` CLI, a starsze są w podmenu. Długie nazwy są na pasku
skracane; całą zobaczysz po najechaniu kursorem.

## Okna bez kontrolek

Firefox udostępnia wszystko, czego agent potrzebuje, bez zrzutu ekranu: kontrolki, pola, obrazy i tekst widocznej
części strony. To lepsza przeglądarka do zadań na pulpicie; przeglądarki oparte na Chromium są odczytywane z obrazu.

Aplikacje oparte na Chromium (Brave, Chrome, Electron) nie udostępniają kontrolek przez AT-SPI, jeśli nie zostały
uruchomione z `--force-renderer-accessibility`. Gdy okno udostępnia mniej niż 8 kontrolek, jego tekst jest odczytywany
przez Tesseract, w języku aplikacji, jeśli zainstalowane są odpowiednie dane, i podawany jako elementy do kliknięcia.
Trwa to około 1 s na każde spojrzenie i pomija ikony oraz puste pola, dla których model prosi o zrzut ekranu.
`"ocr": false` wyłącza tę funkcję.

## Zużycie tokenów

Pasek pokazuje tokeny zużyte przez bieżące zadanie i dzisiaj (nowe wejściowe + wyjściowe, osobno odczyty z pamięci
podręcznej). Po najechaniu kursorem zobaczysz podział na modele i szacunkowy koszt według cennika API. Dzienne sumy są
zapisywane w `~/.local/state/elo_combo-usage.json`.

Dwa kółka na pasku pokazują zużycie planu Claude lub Codex: zewnętrzne dla limitu 5 godzin, wewnętrzne dla tygodnia. Od 75% są
żółte, od 90% czerwone. Po najechaniu kursorem zobaczysz, kiedy limity się odnowią, a kliknięcie je odświeża. Liczby pochodzą z `claude`
i `codex` CLI i nie zużywają tokenów. Przy kluczu API i modelu lokalnym kółek nie ma.

## Współtworzenie

Po sklonowaniu uruchom raz `git config core.hooksPath .githooks`. Od tej pory commity zawierające klucze, hasła, Twój
globalny adres e-mail z gita lub ścieżki do Twojego katalogu domowego będą zatrzymywane. Szczegóły i sposób dodawania
własnych prywatnych słów opisuje `.githooks/check.py`.

## Porównanie z oryginałem dla macOS

To napisana od nowa w Pythonie wersja pomysłu stojącego za [Hyperglide](https://github.com/Szewowsky/Hyperglide),
aplikacją dla macOS w języku Swift. Zachowuje język akcji i sposób korzystania z Claude Code. Części istniejące tylko
w macOS zostały zastąpione:

| Hyperglide dla macOS | elo_combo |
| --- | --- |
| Pasek poleceń w AppKit/SwiftUI | Pasek PyQt6 bez ramki, ustawiany i utrzymywany na wierzchu przez skrypt KWin |
| Accessibility API (odczyt kontrolek) | AT-SPI (`gi.repository.Atspi`) |
| Kliknięcia i pisanie przez CGEvent | Najpierw akcje AT-SPI, potem `ydotool` (uinput); tekst spoza ASCII przez `wl-copy` i wklejanie |
| Lista okien, fokus, pozycja wskaźnika | Jednorazowe skrypty KWin, które odpowiadają przez D-Bus |
| ScreenCaptureKit | `spectacle` (aktywne okno, bez dekoracji), ScreenShot2 z KWin dla zasłoniętego okna |
| `claude -p --input-format stream-json` | Te same flagi, komendy wykonywane w trakcie napływania odpowiedzi |
| Skrót globalny | KGlobalAccel przez D-Bus, domyślnie `Ctrl+Alt+H` |
| Głos (Parakeet, Apple Speech) | Dwukrotne Ctrl: nagrywa mikrofon przez `pw-record`, przepisuje przez `handy --transcribe-file` (lokalny model Handy), wysyła tekst. Jedno naciśnięcie Ctrl kończy, Esc anuluje. Mikrofon wyłącza się sam po 2 minutach ciszy (`dictation_silence_s`) albo po 10 minutach łącznie (`dictation_max_s`); tekst czeka wtedy w pasku na Enter |

Nieprzeniesione: rysowanie na ekranie (`arrow`, `box`, ... stają się tekstem), niezależna od modelu kontrola
przycisków wysyłania i usuwania, ciągła rozmowa, dostawcy OpenCode i dostawcy z kluczem API.

## Licencja

MIT, zobacz [LICENSE](../LICENSE). Oparte na [Hyperglide](https://github.com/Szewowsky/Hyperglide) dla macOS, który
jest oparty na [Glide](https://github.com/kendrekaran/glide). Oba są na licencji MIT.
