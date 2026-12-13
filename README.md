<h1 align="center">Artemis II · Orion</h1>

<p align="center">
  <strong>Od przejazdu na wyrzutnię 39B po wodowanie na Pacyfiku</strong><br>
  Gra 3D po polsku · Solo lub do 4 osób przez Wi-Fi · 8 planet do obejrzenia
</p>

| Windows x64 | Linux x86_64 | Linux x86_64 bez instalacji |
| :---: | :---: | :---: |
| **[Pobierz instalator EXE](https://github.com/bajojajo214/artemis2game/releases/download/v1.0.0/Artemis-II-Windows-x64.exe)** | **[Pobierz instalator SH](https://github.com/bajojajo214/artemis2game/releases/download/v1.0.0/instaluj_artemis.sh)** | **[Pobierz AppImage](https://github.com/bajojajo214/artemis2game/releases/download/v1.0.0/Artemis-II-x86_64.AppImage)** |

<p align="center">
  <a href="https://github.com/bajojajo214/artemis2game/releases/tag/v1.0.0">Wydanie 1.0.0</a> ·
  <a href="https://github.com/bajojajo214/artemis2game/releases/download/v1.0.0/SHA256SUMS.txt">Sumy SHA-256</a> ·
  <a href="#instalacja">Instalacja</a> ·
  <a href="#sterowanie">Sterowanie</a>
</p>

| Przejazd załogi | Orion na orbicie |
| :---: | :---: |
| ![Bus załogi w drodze na wyrzutnię](podglad/bus.png) | ![Widok z etapu ręcznego pilotażu na orbicie](podglad/orbita.png) |

## Pierwsza misja

W menu naciśnij **1**, żeby przejść całą misję. Jeśli chcesz poćwiczyć konkretny etap, wybierz **2** (kokpit i start), **3** (lot orbitalny) lub **4** (powrót na Ziemię).

1. **Dotrzyj do kapsuły.** Podejdź do busa i wciśnij `E`. Dojedź do wyrzutni 39B, wjedź windą na górę i przejdź pomostem do Oriona.
2. **Przygotuj start.** W kokpicie naciskaj kolejno klawisze od `1` do `5`. Po starcie prowadź rakietę zgodnie ze wskazówkami na ekranie.
3. **Przejmij stery na orbicie.** Zbliż się do członu rakiety ICPS. Przez 3 sekundy utrzymaj odległość od celu poniżej 4 m i prędkość poniżej 3 m/s.
4. **Skieruj Oriona ku Księżycowi.** Podczas manewru TLI przytrzymaj spację i puść ją, gdy wskaźnik pokaże 100%.
5. **Wróć na Ziemię.** Po przelocie obok Księżyca reguluj kąt wejścia w atmosferę klawiszami `W` i `S`. Trzymaj wskaźnik w zielonym polu aż do zakończenia manewru.

## Gra przez Wi-Fi

Na wszystkich komputerach uruchomcie tę samą wersję gry i połączcie się z tą samą siecią lokalną. W załodze mogą być maksymalnie cztery osoby.

1. Dowódca wybiera **5 → H**, żeby założyć grę.
2. Pozostali wybierają **5** i naciskają numer załogi na liście. Jeśli lista jest pusta, wystarczy nacisnąć **I**, wpisać adres widoczny w poczekalni dowódcy i zatwierdzić klawiszem **Enter**.
3. Gdy wszyscy są w poczekalni, dowódca naciska **Enter**, żeby rozpocząć misję.

## Planety

Wybierz **6** w menu, żeby obejrzeć Układ Słoneczny w 3D. Klawiszami **1–8** lub strzałkami **← →** przełączaj się między planetami. Przeciągnij myszą, żeby obrócić widok, i użyj kółka do zbliżenia. **R** przywraca domyślną kamerę, a klawiszem **Esc** wrócisz do menu.

| Wybór misji | Tryb Planety |
| :---: | :---: |
| ![Menu główne gry z wyborem etapu misji](podglad/menu.png) | ![Saturn i jego pierścienie w trybie Planety](podglad/saturn.png) |

## Sterowanie

| Etap | Klawisze |
| --- | --- |
| Pieszo | `WASD` ruch · `Shift` bieg · `Spacja` skok · `E` wejście do busa, windy lub kapsuły |
| Za kierownicą | `W` gaz · `S` hamowanie i cofanie · `A` / `D` skręt · `Spacja` hamulec |
| Start | `WASD` sterowanie rakietą · `+` / `-` zmiana tempa lotu |
| Orbita | `WASD` ruch w poziomie · `Spacja` w górę · `Shift` w dół |
| Powrót | `W` płycej · `S` stromiej |
| Kamera | Przeciąganie myszą obraca widok · kółko zmienia zbliżenie · `V` przełącza widok podczas marszu i startu |
| Menu | `F1` pomoc · `G` jakość grafiki · `T` pora dnia · `N` imię pilota |
| Obraz i dźwięk | `F2` widoczność interfejsu w grze poza kokpitem · `F11` pełny ekran · `M` dźwięk |

## Instalacja

Wybierz jeden z trzech pakietów na górze strony. Każdy zawiera Pythona i biblioteki gry. Potrzebujesz sterowników graficznych zgodnych z WGPU, na Linuksie z obsługą Vulkan.

**Windows** — otwórz `Artemis-II-Windows-x64.exe`, przejdź przez instalator i wybierz **Artemis II** w menu Start.

**Linux z instalatorem** — otwórz terminal w katalogu z pobranym plikiem i uruchom poniższe polecenie bez `sudo`.

```bash
bash instaluj_artemis.sh
```

Skrót znajdziesz w menu aplikacji. Polecenie `bash instaluj_artemis.sh --usun` odinstaluje grę i zachowa rekord.

**Linux z AppImage** — w katalogu z pobranym plikiem wykonaj oba polecenia.

```bash
chmod +x Artemis-II-x86_64.AppImage
./Artemis-II-x86_64.AppImage
```

<details>
<summary>Brak FUSE, problemy z dźwiękiem i testowane systemy</summary>

Jeśli w systemie brakuje FUSE, uruchom AppImage w ten sposób lub wybierz instalator SH.

```bash
./Artemis-II-x86_64.AppImage --appimage-extract-and-run
```

Dźwięk na Linuksie wymaga jednego z programów `pw-play`, `paplay` lub `aplay`.

Wersję linuksową sprawdzono na CachyOS. Instalację i uruchomienie wersji Windows sprawdzono w Wine. Test na natywnym Windows pozostaje do wykonania.

</details>

## Dla twórców

<details>
<summary>Uruchomienie z kodu i testy</summary>

Sklonuj repozytorium lub pobierz je przez **Code → Download ZIP**. W katalogu projektu utwórz środowisko z Pythonem 3.13 lub 3.14.

**Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python start.py
```

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe start.py
```

Użyj tego samego interpretera do uruchomienia `test_ruchu.py`, który sprawdza ruch postaci i dojazd do wyrzutni. Aby sprawdzić kilka scen w oknie gry, uruchom `start.py` z argumentem `--test`. Gra zamknie się po teście.

</details>

<details>
<summary>Modele w Blenderze, shadery i budowanie instalatorów</summary>

Scena [Orion.blend](Orion.blend) zawiera bus, koła oraz elementy hełmu i plecaka. Gra wczytuje siatki z [orion.npz](orion.npz). Za oświetlenie, planety i efekty obrazu odpowiadają shadery [scena.wgsl](scena.wgsl) i [obraz.wgsl](obraz.wgsl).

**Zapisz kopię ręcznych zmian w Blenderze.** Poniższe polecenie generuje od nowa i nadpisuje oba pliki modeli.

```bash
blender -b --factory-startup --python-exit-code 1 --python blender_modele.py
```

Do zbudowania pakietów na Linuksie x86_64 potrzebujesz Pythona, pip, curl, binutils i tar.

```bash
bash zbuduj_instalator.sh
```

Skrypt pobiera narzędzia i biblioteki, sprawdza sumy SHA-256 archiwów narzędzi i zapisuje pakiety w `dist/`. Dopisz argument `linux` lub `windows`, żeby zbudować pakiety dla jednego systemu.

</details>

## Licencja

Kod gry i autorskie modele są dostępne na [licencji MIT](LICENSE). Fonty DejaVu mają [osobną licencję](DejaVu-LICENSE.txt).

Artemis II · Orion to niezależna gra fanowska niezwiązana z NASA.
