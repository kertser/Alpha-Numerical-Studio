#!/bin/sh
# Install the AppImage alongside any existing development installation.
set -eu

usage() {
    printf '%s\n' 'Usage: install-linux.sh install FILE.AppImage [--desktop] | uninstall' >&2
    exit 2
}

data=${XDG_DATA_HOME:-"$HOME/.local/share"}
root="$data/alpha-numerical-studio-appimage"
menu="$data/applications/alpha-numerical-studio-appimage.desktop"
image="$root/AlphaNumericalStudio.AppImage"
marker="$root/alpha-package.marker"
case "$root" in
    /*) ;;
    *) exit 2;;
esac
if [ -e "$root" ] || [ -L "$root" ]; then
    [ ! -L "$root" ] && [ -f "$marker" ] &&
        [ "$(cat "$marker")" = "Alpha-Numerical Studio AppImage" ] ||
        { printf '%s\n' "Unmanaged installation path: $root" >&2; exit 1; }
fi

remove_entry() {
    if [ -f "$1" ] && [ -f "$root/launcher.desktop" ] && cmp -s "$1" "$root/launcher.desktop"; then
        rm -- "$1"
    fi
}

case "${1:-}" in
    install)
        [ "$#" -ge 2 ] && [ "$#" -le 3 ] || usage
        [ "$#" -eq 2 ] || [ "$3" = "--desktop" ] || usage
        case "$2" in /*) source=$2;; *) source="$PWD/$2";; esac
        [ -f "$source" ] && [ -x "$source" ] || usage
        case "$root" in *'%'*|*'"'*|*'\'*|*'$'*|*'`'*) printf '%s\n' 'Unsupported character in the installation path' >&2; exit 1;; esac
        desktop=""
        if [ "${3:-}" = "--desktop" ]; then
            desktop_dir=$(xdg-user-dir DESKTOP 2>/dev/null || printf '%s\n' "$HOME/Desktop")
            [ -d "$desktop_dir" ] || { printf '%s\n' "Desktop directory not found: $desktop_dir" >&2; exit 1; }
            desktop="$desktop_dir/Alpha-Numerical Studio (AppImage).desktop"
        fi
        for entry in "$menu" "$desktop"; do
            [ -n "$entry" ] || continue
            if [ -e "$entry" ] || [ -L "$entry" ]; then
                [ ! -L "$entry" ] && [ -f "$root/launcher.desktop" ] && cmp -s "$entry" "$root/launcher.desktop" ||
                    { printf '%s\n' "Unmanaged desktop entry: $entry" >&2; exit 1; }
            fi
        done
        mkdir -p -- "$data/applications"
        stage=$(mktemp -d "$data/.alpha-appimage-install-XXXXXXXX")
        trap 'rm -r -- "$stage"' EXIT
        trap 'exit 1' HUP INT TERM
        (cd "$stage" && "$source" --appimage-extract alpha-numerical-studio.png >/dev/null)
        test -s "$stage/squashfs-root/alpha-numerical-studio.png"
        cat > "$stage/launcher.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Alpha-Numerical Studio (AppImage)
Comment=Engineering simulation and analysis
Exec="$image" --appimage-extract-and-run %f
Icon=$root/alpha-numerical-studio.png
Terminal=false
Categories=Science;Engineering;
EOF
        mkdir -p -- "$root"
        printf '%s\n' 'Alpha-Numerical Studio AppImage' > "$marker"
        install -m 755 -- "$source" "$stage/new.AppImage"
        mv -f -- "$stage/new.AppImage" "$image"
        install -m 644 -- "$stage/squashfs-root/alpha-numerical-studio.png" "$root/alpha-numerical-studio.png"
        install -m 644 -- "$stage/launcher.desktop" "$root/launcher.desktop"
        install -m 644 -- "$root/launcher.desktop" "$menu"
        if [ -n "$desktop" ]; then
            install -m 755 -- "$root/launcher.desktop" "$desktop"
            printf '%s\n' "$desktop" > "$root/desktop-path"
        fi
        printf '%s\n' "Installed: $image"
        ;;
    uninstall)
        [ "$#" -eq 1 ] || usage
        [ -f "$marker" ] || exit 0
        remove_entry "$menu"
        if [ -f "$root/desktop-path" ]; then
            IFS= read -r desktop < "$root/desktop-path"
            remove_entry "$desktop"
        fi
        rm -f -- "$image" "$marker" "$root/alpha-numerical-studio.png" "$root/launcher.desktop" "$root/desktop-path"
        rmdir -- "$root" 2>/dev/null || :
        ;;
    *) usage;;
esac
