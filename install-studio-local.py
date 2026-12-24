#!/usr/bin/env python3
"""Install a local Studio application-menu entry for the current Linux user."""
import argparse
import os
from pathlib import Path


def quote(path):
    # Desktop Entry Exec quoting, not a shell command.
    value = str(path)
    if any(char in value for char in '\r\n\0'):
        raise ValueError("Invalid desktop entry path")
    for char in ('\\', '"', '$', chr(96)):
        value = value.replace(char, '\\' + char)
    return '"' + value.replace('\\', '\\\\').replace('%', '%%') + '"'


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path, help="Local Studio project directory")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    destination = data / 'applications/alpha-numerical-studio.desktop'
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = quote(root / 'review-studio.sh') + ' ' + quote(args.project.absolute())
    destination.write_text(f"""[Desktop Entry]
Type=Application
Name=Alpha-Numerical Studio
Comment=Open the local engineering workbench
Exec={command}
Icon={root}/web/public/identity/studio.svg
Terminal=true
Categories=Science;Engineering;
""", encoding="utf-8")
    print(f"Installed {destination}")
