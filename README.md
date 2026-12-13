# Artemis II • Orion

Poprowadź załogę od kwater astronautów do wyrzutni, wystartuj w kapsule Orion i wróć na Ziemię po przelocie obok Księżyca. Zagraj samodzielnie lub z załogą do czterech osób w sieci lokalnej. W trybie **Planety** obejrzysz osiem planet Układu Słonecznego w 3D.

![Artemis II w grze](podglad/menu.png)

## Pobierz wersję 1.0.0

| System | Pakiet | Jak uruchomić |
| --- | --- | --- |
| Linux x86_64 | [Instalator offline](https://github.com/bajojajo214/artemis2game/releases/download/v1.0.0/instaluj_artemis.sh) | `bash instaluj_artemis.sh` bez sudo. Gra pojawi się w menu aplikacji. |
| Linux x86_64 | [AppImage](https://github.com/bajojajo214/artemis2game/releases/download/v1.0.0/Artemis-II-x86_64.AppImage) | Nadaj prawo wykonywania i otwórz plik. |
| Windows x64 | [Instalator EXE](https://github.com/bajojajo214/artemis2game/releases/download/v1.0.0/Artemis-II-Windows-x64.exe) | Otwórz instalator i wybierz Artemis II w menu Start. |

Wystarczy jeden pakiet. Wszystkie trzy zawierają interpreter i biblioteki gry. [Sumy kontrolne SHA-256](https://github.com/bajojajo214/artemis2game/releases/download/v1.0.0/SHA256SUMS.txt)

Gra wymaga sterowników graficznych zgodnych z WGPU. Na Linuksie wykorzystuje Vulkan. Wersję linuksową uruchomiono na CachyOS. Instalację i uruchomienie wersji Windows sprawdzono w Wine. Test na natywnym Windows pozostaje do wykonania.

### Linux

```bash
chmod +x Artemis-II-x86_64.AppImage
./Artemis-II-x86_64.AppImage
```

Jeśli FUSE jest niedostępny, użyj `./Artemis-II-x86_64.AppImage --appimage-extract-and-run`. Instalator SH działa również bez montowania FUSE. Dodaje skrót w menu i na istniejącym pulpicie. Polecenie `bash instaluj_artemis.sh --usun` usuwa tę wersję gry z zachowaniem rekordu. Dźwięk korzysta z dostępnego w systemie programu `pw-play`, `paplay` albo `aplay`.

## Sterowanie

| Klawisze | Działanie |
| --- | --- |
| Enter, 1–4 | Pełna misja lub wybrany etap |
| 5 | Wspólna gra przez Wi-Fi. Użyjcie tej samej wersji i wspólnej sieci lokalnej. |
| 6 | Planety. Wybieraj obiekty klawiszami 1–8, strzałkami lub myszą. |
| WASD, Shift, Spacja, E | Chodzenie, bieg, skok, interakcja |
| W, S, A/D, Spacja w busie | Gaz, hamowanie i cofanie, skręt, hamulec |
| 1–5 w kokpicie | Lista kontrolna przed startem |
| Mysz, kółko, V | Obrót kamery, zbliżenie, zmiana widoku |
| G, T, N | Jakość grafiki, pora dnia i imię pilota w menu |
| F1, F2, F11, M | Pomoc w menu, ukrycie HUD, pełny ekran, dźwięk |

| Bus załogi | Orbita | Saturn |
| --- | --- | --- |
| ![Bus](podglad/bus.png) | ![Orbita](podglad/orbita.png) | ![Saturn](podglad/saturn.png) |

## Uruchomienie z kodu

Pobierz kod przez **Code → Download ZIP** lub sklonuj repozytorium. W katalogu projektu utwórz środowisko Python 3.13 lub 3.14.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python start.py
```

Na Windows użyj `.venv\Scripts\python.exe`. Skrypt `test_ruchu.py` sprawdza ruch i dojazd do wyrzutni. Uruchomienie `start.py --test` sprawdza kilka scen w oknie i kończy grę.

## Modele i budowanie

- `Orion.blend` zawiera bus, koła oraz elementy hełmu i plecaka. Gra czyta wyeksportowane siatki z `orion.npz`. Polecenie `blender -b --factory-startup --python-exit-code 1 --python blender_modele.py` generuje oba pliki ponownie. Przed uruchomieniem zapisz kopię ręcznych zmian w scenie.
- `scena.wgsl` i `obraz.wgsl` odpowiadają za oświetlenie, planety i efekty obrazu.
- Na Linuksie x86_64 z Pythonem, pip, curl, binutils i tar uruchom `bash zbuduj_instalator.sh`. Wyniki znajdziesz w `dist/`. Możesz też wybrać `linux` lub `windows` jako argument. Pierwsze budowanie pobiera narzędzia i biblioteki. Skrypt sprawdza SHA-256 archiwów narzędzi.

Kod gry i autorskie modele są dostępne na [licencji MIT](LICENSE). Fonty mają [oddzielne warunki](DejaVu-LICENSE.txt). Projekt jest niezależną grą fanowską niezwiązaną z NASA.

