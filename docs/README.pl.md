<p align="center"><img src="images/banner.pl.png" alt="elo_combo. Nie klikaj. Powiedz."></p>

# elo_combo

**Nie klikaj. Powiedz. Twój komputer robi, co mówisz.**

Naciśnij dwa razy Ctrl i mów albo wpisz polecenie. Agent AI wykona zadanie na Twoim prawdziwym pulpicie w Linuksie, używając
Twojej myszy, klawiatury i okien.

Dla **KDE Plasma 6 na Waylandzie**. Działa z Claude, Codex albo lokalnym modelem w Ollama. Za darmo, na licencji MIT.

[English](../README.md) · **Polski** · [Deutsch](README.de.md) · [Español](README.es.md) ·
[Français](README.fr.md) · [Português (Brasil)](README.pt-BR.md) · [简体中文](README.zh-CN.md) ·
[日本語](README.ja.md)

https://github.com/user-attachments/assets/0eb356eb-e6ef-43c1-8f76-5b25180f318c

## Co potrafi

- **Działa w programach, które już masz.** Odczytuje przyciski, pola i tekst aktywnego okna, a potem klika i pisze.
- **Najpierw pyta.** Zanim model zobaczy program lub zacznie go obsługiwać, wybierasz: wcale, tylko w tym zadaniu albo zawsze.
- **Dzieli się z Tobą komputerem.** Ruszysz myszą, a on poczeka. Zadanie możesz też wysłać do osobnej, ukrytej przeglądarki
  i pracować dalej.
- **Zatrzymuje się na życzenie.** Naciśnij dwa razy Esc w dowolnym oknie.
- **Pamięta, jak to zrobić.** Zapisz skończone zadanie jako makro i uruchamiaj je po nazwie albo według harmonogramu.
- **Oszczędza tokeny.** Zwykle wysyła modelowi krótką listę przycisków i tekstu, a nie zrzut ekranu. Zrzut idzie tylko wtedy, gdy model o niego poprosi, i możesz to wyłączyć. Czekanie nic nie kosztuje.
- **Obywa się bez modelu, gdy może.** „Nowa karta”, „cofnij” czy „otwórz Dolphin” działają na Twoim komputerze i nie zużywają
  tokenów.

<img src="images/bar-question.png" width="700" alt="Pasek w trakcie zadania (zrzut po angielsku): elo_combo pyta, czy może użyć Firefoksa">

<img src="images/bar-reply.png" width="700" alt="Pasek po zadaniu, z odpowiedzią (zrzut po angielsku)">

## Zanim zaczniesz

AI z dostępem do myszy i klawiatury może się pomylić. Warto wiedzieć:

- **Co opuszcza Twój komputer.** Zawartość okna, a także zrzuty ekranu, jeśli są używane, trafiają do dostawcy modelu: do Anthropic
  w przypadku Claude, do OpenAI w przypadku Codex. Z lokalnym modelem w Ollama zostają na Twoim komputerze.
- **Czego pilnuje kod.** Uprawnienia programów są sprawdzane przed każdym spojrzeniem i każdą czynnością, niezależnie od tego, co
  napisze model. Okna haseł i autoryzacji (polkit, KWallet, pinentry) są zawsze zablokowane. Terminale są niedostępne, dopóki
  na nie nie pozwolisz. Samo otwarcie programu po nazwie nie wymaga zgody.
- **Czego kod nie pilnuje.** Model ma polecenie, żeby pytać, zanim coś wyśle, kupi lub usunie, ale to tylko polecenie. Pilnuj
  ważnych zadań.
- **Dostęp do klawiatury.** Podwójny Ctrl i podwójny Esc wymagają, żeby Twój użytkownik był w grupie `input`. Każdy uruchomiony
  przez Ciebie program może wtedy też odczytywać klawiaturę. Bez tej grupy używaj `Ctrl+Alt+H` i przycisku Stop.

Więcej w części [Uprawnienia aplikacji](GUIDE.pl.md#uprawnienia-aplikacji).

## Instalacja

Potrzebna jest sesja Plasma 6 na Waylandzie. elo_combo nie działa w Cinnamonie, GNOME ani na X11.

Program powstaje i jest używany na Linux Mint 27 z doinstalowaną Plasmą 6.6, używaną zamiast domyślnego pulpitu. Inne dystrybucje nie były sprawdzane, a nazwy pakietów mogą się
różnić. Jeśli spróbujesz na innej, [napisz](https://github.com/Kaspral1/elo_combo/issues), jak poszło.

1. Zainstaluj pakiety (nazwy dla Ubuntu 26.04 i Mint 27). `ydotool` musi być w wersji 1.0 lub nowszej:

   ```sh
   sudo apt install git python3-pyqt6 python3-gi gir1.2-atspi-2.0 python3-evdev ydotool kde-spectacle wl-clipboard qdbus-qt6 libgtk-3-bin
   ```

2. Przygotuj jedno z tych trzech. elo_combo samo je wykryje:

   - **Claude**: zainstaluj [Claude Code CLI](https://code.claude.com/docs/en/setup) i uruchom raz `claude`, żeby się zalogować, albo
     użyj własnego klucza API
   - **Codex**: zainstaluj [Codex CLI](https://developers.openai.com/codex/cli) i uruchom `codex login`
   - **Ollama**: zainstaluj [Ollamę](https://ollama.com/download) i pobierz model. Jest darmowa i działa na Twoim komputerze

3. Pozwól na wirtualną mysz i podwójny Ctrl, a potem wyloguj się i zaloguj ponownie:

   ```sh
   sudo usermod -aG input "$USER"
   ```

4. Pobierz elo_combo i uruchom:

   ```sh
   git clone https://github.com/Kaspral1/elo_combo.git
   cd elo_combo
   ./install.sh
   elo_combo
   ```

Jeśli terminal nie znajduje polecenia `elo_combo`, otwórz nowy albo wyloguj się i zaloguj ponownie.

Otwórz **⚙** > **Modele**, żeby zobaczyć, co jest podłączone, i wybrać model.

<img src="images/settings-models.png" width="600" alt="Ustawienia, zakładka Modele (zrzut po angielsku): Claude, Codex i Ollama z ich stanem">

Teraz naciśnij `Ctrl+Alt+H` i wpisz coś, na przykład „otwórz Dolphin”.

`install.sh` zmienia tylko Twoje konto użytkownika: tworzy dowiązanie `~/.local/bin/elo_combo`, dodaje wpisy w menu i autostarcie,
włącza usługę użytkownika `ydotool` i robi kopię interpretera Pythona, której KWin pozwala robić zdjęcia pojedynczych okien. Wypisuje
też brakujące programy. Nie usuwaj sklonowanego folderu, bo aplikacja działa właśnie z niego.

### Dodatki

| Do czego | Co zainstalować |
| --- | --- |
| Własny klucz API Anthropic, trzymany w KWallet | `gir1.2-secret-1` |
| Głos | [Handy](https://github.com/cjpais/Handy) z modelem mowy oraz `pipewire-bin` |
| Okna, które nie udostępniają przycisków ani tekstu | `tesseract-ocr` i `tesseract-ocr-pol` |
| Zadania w tle | Brave, Chrome lub Chromium |
| Skrypty pisane przez agenta, uruchamiane w piaskownicy | `bubblewrap` |
| Czytanie plików PDF | `poppler-utils` |
| Czytanie odpowiedzi na głos | [Piper](GUIDE.pl.md#czytanie-na-głos) lub `spd-say` |

## Obsługa

| Zrób to | Żeby |
| --- | --- |
| Dwa razy Ctrl | Powiedzieć zadanie; jeden Ctrl kończy nagranie |
| `Ctrl+Alt+H` | Wpisać zadanie |
| `Ctrl+Alt+P` | Wstrzymać lub wznowić |
| Dwa razy Esc | Zatrzymać |
| **⚙** na pasku | Zmienić uprawnienia, język, limit kroków, głos i inne ustawienia |

W terminalu: `elo_combo toggle`, `history`, `files`, `notes`, `settings`, `pause`, `stop`, `quit`.

## Jak to działa

1. **Aplikacja patrzy.** Spisuje kontrolki i tekst aktywnego okna przez interfejs dostępności (AT-SPI). Jeśli okno ich nie
   udostępnia, odczytuje tekst z obrazu. Model może też poprosić o zrzut ekranu.
2. **Model odpowiada krótkimi komendami**, takimi jak `click #12` albo `type "hello"`. Są wykonywane, gdy odpowiedź jeszcze napływa.
3. **Aplikacja patrzy ponownie** i działa dalej, aż skończy zadanie. W każdej chwili możesz coś dodać do polecenia.

## Więcej

W [przewodniku](GUIDE.pl.md) są [frazy bez modelu i makra](GUIDE.pl.md#bez-modelu), [ustawienia](GUIDE.pl.md#ustawienia),
[przeglądarka w tle](GUIDE.pl.md#przeglądarka-w-tle), [oszczędzanie tokenów](GUIDE.pl.md#oszczędzanie-tokenów),
[folder agenta](GUIDE.pl.md#folder-agenta), [problemy](GUIDE.pl.md#gdy-coś-się-zepsuje) i
[aktualizacja z hyperglide-linux](GUIDE.pl.md#aktualizacja-z-hyperglide-linux).

## Współtworzenie

Zgłoszenia błędów są mile widziane, zwłaszcza z innych dystrybucji. Po sklonowaniu uruchom raz `git config core.hooksPath .githooks`.
Commity z kluczami, hasłami, Twoim globalnym adresem e-mail z gita lub ścieżkami do katalogu domowego będą wtedy zatrzymywane.
Szczegóły i sposób dodania własnych prywatnych słów są w `.githooks/check.py`.

## Licencja

MIT, zobacz [LICENSE](../LICENSE). Projekt powstał na podstawie [Hyperglide](https://github.com/Szewowsky/Hyperglide) dla macOS, a ten na
podstawie [Glide](https://github.com/kendrekaran/glide). Oba są na licencji MIT.
[Co zmieniono dla Linuksa](GUIDE.pl.md#porównanie-z-oryginałem-dla-macos).
