#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
umask 077
export ALPHA_NUMERICAL_OFFLINE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
export PYTHONPATH="$PWD"
if [ -x .venv/bin/python3 ]; then export PATH="$PWD/.venv/bin:$PATH"; fi
if [ "${1:-}" = --server-only ]; then
  shift
  export QT_QPA_PLATFORM=offscreen
  exec .venv/bin/python -m web.host "$@"
fi
if ! command -v node >/dev/null && [ -s "$HOME/.nvm/nvm.sh" ]; then source "$HOME/.nvm/nvm.sh"; fi
if [ "$#" = 0 ] || [[ "$1" = --* ]]; then
  mkdir -p "${XDG_DATA_HOME:-$HOME/.local/share}/alpha-numerical-workbench"
  project=busbar
  if [[ " $* " == *" --cad "* ]]; then project=cad; fi
  set -- "${XDG_DATA_HOME:-$HOME/.local/share}/alpha-numerical-workbench/$project" "$@"
fi
if [[ " $* " == *" --desktop "* ]]; then
  node web/launch.mjs "$@" || {
    zenity --error --title='Alpha-Numerical Studio' --text='Unable to open Studio. Check the local installation and project lock. Run review-studio.sh in a terminal for diagnostics.'
    exit 1
  }
else
  exec node web/launch.mjs "$@"
fi
