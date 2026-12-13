#!/usr/bin/env bash
# Wspólny instalator i program startowy AppImage. Wartości wpisuje pakuj.py.
set -euo pipefail
umask 022
mode='@MODE@'
url='@URL@'
digest='@SHA256@'
version='@VERSION@'
base="${XDG_DATA_HOME:-$HOME/.local/share}"
target="$base/artemis2-orion"
menu="$base/applications/artemis2-orion.desktop"
desktop=""
dialog=""
tmp=""
if [[ $mode == appimage ]]; then
    target="${XDG_CACHE_HOME:-$HOME/.cache}/artemis2-appimage/$digest"
    if [[ ! -t 2 && -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" && ${1:-} != --test ]]; then
        for d in zenity kdialog xmessage; do
            if command -v "$d" >/dev/null; then dialog=$d; break; fi
        done
    fi
else
    if command -v xdg-user-dir >/dev/null; then
        desktop="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
    fi
    if [[ -z "$desktop" || "$desktop" == "$HOME" ]]; then
        for folder in "$HOME/Pulpit" "$HOME/Desktop"; do
            if [[ -d "$folder" ]]; then desktop="$folder"; break; fi
        done
    fi
fi
cleanup() {
    exec 3>&-
    if [[ -n "$tmp" ]]; then rm -rf -- "$tmp"; fi
}
trap cleanup EXIT
fail() {
    exec 3>&-
    echo "Artemis II • Orion — $*" >&2
    case "$dialog" in
        zenity) zenity --error --title="Artemis II" --text="$*" || true ;;
        kdialog) kdialog --title "Artemis II" --error "$*" || true ;;
        xmessage) xmessage -center "Artemis II — $*" || true ;;
    esac
    exit 1
}
[[ "$target" == /* && "$target" != *$'\n'* ]] || fail "Potrzebna jest pełna ścieżka katalogu danych."
if [[ -e "$target" || -L "$target" ]]; then
    [[ -f "$target/.artemis2-orion" && ! -L "$target" ]] || fail "Folder $target należy do innej instalacji."
fi
case "${1:-}" in
    --usun)
        if [[ -f "$target/.artemis2-orion" ]]; then
            rm -rf -- "$target"
            if [[ $mode == sh ]]; then
                rm -f -- "$menu"
                if [[ -n "$desktop" && "$desktop" != "$HOME" ]]; then
                    rm -f -- "$desktop/artemis2-orion.desktop"
                fi
            fi
        fi
        echo "Gra usunięta. Postępy zachowane."
        exit 0 ;;
    --pomoc|--help)
        echo "Artemis II $version  [--sprawdz | --usun]"
        exit 0 ;;
    ""|--sprawdz) ;;
    *) [[ $mode == appimage ]] || fail "Nieznana opcja. Użyj --pomoc." ;;
esac
[[ $(uname -m) == x86_64 && $(uname -s) == Linux ]] || fail "Ta wersja wymaga Linuksa x86_64."
if [[ ${1:-} != --sprawdz ]]; then
    [[ $EUID -ne 0 ]] || fail "Uruchom bez sudo."
    if [[ $mode == appimage && -x "$target/AppRun" && -r "$target/gra/start.py" && $(cat "$target/.artemis2-orion") == "$digest" ]]; then
        exec "$target/AppRun" "$@"
    fi
fi
for cmd in tar gzip sha256sum; do
    command -v "$cmd" >/dev/null || fail "Brakuje programu $cmd."
done
parent="$(dirname "$target")"
mkdir -p "$parent" || fail "Brak dostępu do katalogu danych."
tmp="$(mktemp -d "$parent/.orion.XXXXXXXX")" || fail "Nie udało się przygotować katalogu."
if [[ $dialog == zenity ]]; then
    exec 3> >(zenity --progress --title="Artemis II • Orion" --text="Pobieranie i sprawdzanie gry $version…" --pulsate --auto-close --no-cancel || true)
fi
echo "Pobieram Artemis II $version z GitHuba…"
archive="$tmp/gra.tar.gz"
if command -v curl >/dev/null; then
    curl -q --proto '=https' --proto-redir '=https' -fL --retry 2 --connect-timeout 20 --max-time 900 --progress-bar -o "$archive" "$url" ||
        fail "Pobieranie nie powiodło się. Sprawdź połączenie z GitHubem i spróbuj ponownie."
elif command -v wget >/dev/null; then
    wget --https-only --timeout=30 --tries=3 -O "$archive" "$url" || fail "Nie udało się pobrać gry z GitHuba."
else
    fail "Zainstaluj curl lub wget."
fi
echo "Sprawdzam SHA-256…"
( cd "$tmp" && echo "$digest  gra.tar.gz" | sha256sum -c - ) || fail "Suma kontrolna pliku jest niezgodna. Instalacja przerwana."
if [[ ${1:-} == --sprawdz ]]; then exit 0; fi

new="$tmp/game"
mkdir "$new"
tar -xzf "$archive" -C "$new" || fail "Nie udało się rozpakować gry. Sprawdź wolne miejsce."
[[ -x "$new/AppRun" && -x "$new/python/bin/python3" && -r "$new/gra/start.py" ]] || fail "Niepełny pakiet."
echo "$digest" > "$new/.artemis2-orion"
if [[ $mode == sh ]]; then
    mkdir -p "$base/applications"
    exec_path=$(printf '%s' "$target/AppRun" | sed -e 's/["`$\\]/\\&/g' -e 's/\\/\\\\/g' -e 's/%/%%/g')
    cat > "$tmp/menu" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Artemis II • Orion
Comment=Misja księżycowa i osiem planet
Exec="$exec_path"
Icon=$target/artemis2.png
Terminal=false
Categories=Game;Simulation;
DESKTOP
fi
if [[ -d "$target" ]]; then mv "$target" "$tmp/old"; fi
if ! mv -T "$new" "$target"; then
    if [[ -d "$tmp/old" && ! -e "$target" ]]; then mv "$tmp/old" "$target"; fi
    fail "Nie udało się przenieść gry."
fi
if [[ $mode == appimage ]]; then
    cleanup
    trap - EXIT
    exec "$target/AppRun" "$@"
fi
install -m 755 "$tmp/menu" "$menu"
if [[ -d "$desktop" && "$desktop" != "$HOME" && -w "$desktop" ]]; then
    install -m 755 "$menu" "$desktop/artemis2-orion.desktop"
fi
echo "Gotowe. Uruchom Artemis II • Orion z menu gier lub przez $target/AppRun"
