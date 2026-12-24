#!/usr/bin/env bash
# Linux x86-64, CPython 3.12. Run once with package and browser download access.
set -euo pipefail
cd "$(dirname "$0")"
umask 077
unset PYTHONPATH
node -e 'const [major,minor]=process.versions.node.split(".").map(Number);if(major!==22||minor<18)throw Error("Use Node 22.18+ in the Node 22 line")'
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r web/review-linux.txt
.venv/bin/python -m pip check
mkdir -p .cache
if [ ! -e .cache/vtk.tar.gz ]; then
  curl -fsSL --retry 3 -H 'Accept: application/vnd.github.raw+json' \
    https://api.github.com/repos/Kitware/vtk-wasm/git/blobs/3a860af0e73ed5d403d8ca9d060121c191124880 \
    -o .cache/vtk.download
  echo '26bfda47ea109e9c61036e8f02626805be971ed462ea7ad22ff502438ba1d363  .cache/vtk.download' | sha256sum --check
  mv .cache/vtk.download .cache/vtk.tar.gz
fi
.venv/bin/python -c 'from web.runtime import assets; assets()'
cd web
npm ci --ignore-scripts --no-audit --no-fund
if [ "${1:-}" != --server-only ]; then node_modules/.bin/playwright install chromium; fi
npm run build
