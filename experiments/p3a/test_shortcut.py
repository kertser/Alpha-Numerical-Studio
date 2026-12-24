import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="XDG integration")
def test_menu_entry(tmp_path):
    root = Path(__file__).resolve().parents[2]
    project = tmp_path / "Busbar 10% $literal"
    subprocess.run([sys.executable, root / "install-studio-local.py", project],
                   check=True, env=dict(os.environ, XDG_DATA_HOME=str(tmp_path)))
    shortcut = tmp_path / "applications/alpha-numerical-studio.desktop"
    text = shortcut.read_text()
    assert 'review-studio.sh" "' in text and r'Busbar 10%% \\$literal' in text
    assert "Terminal=true" in text and "identity/studio.svg" in text
    assert not project.exists()
    if shutil.which("desktop-file-validate"):
        subprocess.run(["desktop-file-validate", shortcut], check=True)
