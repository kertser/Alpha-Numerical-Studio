"""Find an admitted Studio runtime without changing the user's default Node installation."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SUPPORTED = "Node 22.18+ (22.x reference) or Node 26.x (compatibility checks required)"


def supported(version):
    return bool(re.fullmatch(r"v22\.(?:1[89]|[2-9]\d|[1-9]\d{2,})\.\d+|v26\.\d+\.\d+", version))


def candidates():
    """Prefer PATH, then common user-managed side-by-side installations."""
    if path := os.environ.get("STUDIO_NODE"):
        if not Path(path).is_absolute():
            raise ValueError("STUDIO_NODE must point to an absolute Node executable")
        yield Path(path)
        return
    binary = "node.exe" if sys.platform == "win32" else "bin/node"
    yield Path(__file__).resolve().parents[1]/"runtime"/binary
    yield Path.home()/".alpha-numerical-studio"/"runtime"/binary
    if path := shutil.which("node"):
        yield Path(path)
    home = Path.home()
    if sys.platform == "win32":
        local = Path(os.environ.get("LOCALAPPDATA", home/"AppData/Local"))
        yield local/"Programs/nodejs/node.exe"
        yield from (local/"fnm/node-versions").glob("v*/installation/node.exe")
        yield from (local/"Volta/tools/image/node").glob("*/node.exe")
        root = Path(os.environ.get("NVM_HOME", home/"AppData/Roaming/nvm"))
        yield from sorted(root.glob("v*/node.exe"), reverse=True)
        yield Path(os.environ.get("ProgramFiles", "C:/Program Files"))/"nodejs/node.exe"
        yield from sorted((home/"AppData/Roaming/fnm/node-versions").glob("v*/installation/node.exe"))
    else:
        root = Path(os.environ.get("NVM_DIR", home/".nvm"))/"versions/node"
        yield from sorted(root.glob("v*/bin/node"), reverse=True)
        yield from sorted((home/".local/share/fnm/node-versions").glob("v*/installation/bin/node"))
        yield Path("/usr/local/bin/node")
        yield Path("/usr/bin/node")


def find_node():
    seen = []
    for path in dict.fromkeys(candidates()):
        if not path.is_file():
            continue
        try:
            version = subprocess.check_output([str(path), "--version"], text=True, timeout=6,
                                              stderr=subprocess.DEVNULL, creationflags=HIDDEN).strip()
        except (subprocess.SubprocessError, OSError):
            version = "unavailable"
        if supported(version):
            return str(path), version
        seen.append(version)
    raise RuntimeError(f"Install {SUPPORTED} or set STUDIO_NODE to its executable. "
                       f"Found {', '.join(seen) or 'no runtime'}.")


if __name__ == "__main__":
    try:
        print(Path(find_node()[0]).parent)
    except Exception as exc:
        sys.exit(str(exc))
