#!/bin/sh
# Same XDG scope as install-linux.sh. Run in the extracted private client directory.
set -eu
cd "$(dirname "$0")"
python3 -B tools/development.py --install-shortcut
