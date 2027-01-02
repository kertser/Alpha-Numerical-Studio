#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec python3 -I -B tools/install_review_manager.py
