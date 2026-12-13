#!/usr/bin/env bash
# Instalator offline Artemis II dla Linux x86_64.
set -euo pipefail
umask 022
base="${XDG_DATA_HOME:-$HOME/.local/share}"
target="$base/artemis2-orion"
menu="$base/applications/artemis2-orion.desktop"
desktop=""
if command -v xdg-user-dir >/dev/null; then
    desktop="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
fi
if [[ -z "$desktop" || "$desktop" == "$HOME" ]]; then
    for folder in "$HOME/Pulpit" "$HOME/Desktop"; do
        if [[ -d "$folder" ]]; then desktop="$folder"; break; fi
    done
fi
fail() { echo "Błąd instalacji. $*" >&2; exit 1; }
[[ "$base" == /* && "$base" != "/" ]] || fail "Potrzebna jest pełna ścieżka katalogu danych."
if [[ -e "$target" || -L "$target" ]]; then
    [[ -f "$target/.artemis2-orion" && ! -L "$target" ]] || fail "Folder $target należy do innej instalacji."
fi
case "${1:-}" in
    --usun)
        if [[ -f "$target/.artemis2-orion" ]]; then
            rm -rf -- "$target"
            rm -f -- "$menu"
            if [[ -n "$desktop" && "$desktop" != "$HOME" ]]; then
                rm -f -- "$desktop/artemis2-orion.desktop"
            fi
        fi
        echo "Gra usunięta. Postępy zachowane."
        exit 0 ;;
    --pomoc|--help)
        echo "bash instaluj_artemis.sh [--sprawdz | --usun]"
        exit 0 ;;
    ""|--sprawdz) ;;
    *) fail "Nieznana opcja. Użyj --pomoc." ;;
esac
[[ "$(uname -m)" == x86_64 && "$(uname -s)" == Linux ]] || fail "Ta wersja wymaga Linuksa x86_64."
if [[ "${1:-}" != --sprawdz ]]; then
    [[ $EUID -ne 0 ]] || fail "Uruchom instalator bez sudo."
fi
mkdir -p "$base"
tmp="$(mktemp -d "$base/.orion.XXXXXXXX")"
trap 'rm -rf -- "$tmp"' EXIT
start=$(awk '/^__ARCHIWUM_ORION__$/ {print NR+1; exit}' "$0")
tail -n +"$start" "$0" > "$tmp/game.AppImage"
echo "Sprawdzam spójność plików…"
( cd "$tmp" && echo "@SHA256@  game.AppImage" | sha256sum -c - ) || fail "Pobierz instalator ponownie."
if [[ "${1:-}" == --sprawdz ]]; then exit 0; fi
chmod +x "$tmp/game.AppImage"
echo "Rozpakowuję grę…"
( cd "$tmp" && ./game.AppImage --appimage-extract >/dev/null ) || fail "Nie udało się rozpakować gry."
new="$tmp/squashfs-root"
[[ -x "$new/AppRun" && -r "$new/gra/gra.py" ]] || fail "Niepełny pakiet."
touch "$new/.artemis2-orion"
mkdir -p "$base/applications"
cat > "$tmp/skrót" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Artemis II • Orion
Comment=Misja księżycowa i osiem planet
Exec="$target/AppRun"
Icon=$target/artemis2.png
Terminal=false
Categories=Game;Simulation;
DESKTOP
if [[ -d "$target" ]]; then mv "$target" "$tmp/old"; fi
if ! mv "$new" "$target"; then
    if [[ -d "$tmp/old" ]]; then mv "$tmp/old" "$target"; fi
    fail "Nie udało się przenieść gry."
fi
install -m 755 "$tmp/skrót" "$menu"
if [[ -d "$desktop" && "$desktop" != "$HOME" && -w "$desktop" ]]; then
    install -m 755 "$menu" "$desktop/artemis2-orion.desktop"
fi
echo "Gotowe. Uruchom Artemis II • Orion z menu gier lub przez $target/AppRun"
exit 0
__ARCHIWUM_ORION__
