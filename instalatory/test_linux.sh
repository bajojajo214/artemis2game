#!/usr/bin/env bash
# Testuje instalację z przygotowanego pakietu przed wysłaniem go do GitHub Releases.
set -euo pipefail
cd "$(dirname "$0")/../dist"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export HOME="$tmp/dom testowy" XDG_DATA_HOME="$tmp/dane testowe" XDG_CACHE_HOME="$tmp/cache" XDG_CONFIG_HOME="$tmp/config"
export PATH="$tmp:$PATH" ARCHIVE="$PWD/gra-linux-x64.tar.gz"
unset DISPLAY WAYLAND_DISPLAY
mkdir -p "$HOME/Desktop"
cat > "$tmp/curl" <<'STUB'
#!/usr/bin/env bash
set -eu
while [[ $1 != -o ]]; do shift; done
[[ $3 == https://github.com/*/*/releases/download/v*/gra-linux-x64.tar.gz ]]
cp "$ARCHIVE" "$2"
STUB
chmod +x "$tmp/curl"
sha256sum --check SHA256SUMS.txt
bash instaluj_artemis.sh
game="$XDG_DATA_HOME/artemis2-orion"
test -x "$game/AppRun"
test -s "$game/gra/start.py"
test -s "$XDG_DATA_HOME/applications/artemis2-orion.desktop"
test -s "$HOME/Desktop/artemis2-orion.desktop"
"$game/python/bin/python3" -B -c "import wgpu, numpy, PIL"
./Artemis-II-x86_64.AppImage --appimage-extract-and-run --sprawdz
before=$(sha256sum "$game/gra/start.py")
echo uszkodzony > "$tmp/bad"
if ARCHIVE="$tmp/bad" bash instaluj_artemis.sh > "$tmp/errors" 2>&1; then
    echo "Instalator przyjął uszkodzony pakiet." >&2
    exit 1
fi
grep -q 'niezgodna' "$tmp/errors"
[[ "$before" == "$(sha256sum "$game/gra/start.py")" ]]
bash instaluj_artemis.sh --usun
test ! -e "$game"
test ! -e "$HOME/Desktop/artemis2-orion.desktop"
echo "Test instalatora, AppImage i ochrony poprzedniej wersji zakończony pomyślnie."
