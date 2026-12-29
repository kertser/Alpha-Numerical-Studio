"""Build unsigned private review installers from a committed tree. No TUF changes."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# Upstream release digests. Keep the runtime distributions and their notices intact.
RUNTIMES = {
    "python.tar.gz": ("https://github.com/astral-sh/python-build-standalone/releases/download/20250818/cpython-3.12.11+20250818-x86_64-pc-windows-msvc-install_only.tar.gz",
                      "a6bc8c4658a758ec0c111b5f887f80595943fd84f28bbbaea6e7e30c7815dd26"),
    "git.zip": ("https://github.com/git-for-windows/git/releases/download/v2.53.0.windows.1/MinGit-2.53.0-64-bit.zip",
                "82b562c918ec87b2ef5316ed79bb199e3a25719bb871a0f10294acf21ebd08cd"),
    "node.zip": ("https://nodejs.org/dist/v22.23.0/node-v22.23.0-win-x64.zip",
                 "425a5bd68cc95e8eb16bcccd0a75081b48983fc6a26f67126bd4d6c7198231e8"),
}


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    version = revision[:12]
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp)
        root = stage/"manager"
        root.mkdir()
        names = ["tools/"+name+".py" for name in ("development", "dev_manager", "install_review_manager", "node_runtime", "start_manager", "tutorial_models")]
        names += ["LICENSE", "NOTICE.md", "web/public/identity/studio.ico", "web/public/identity/studio.svg",
                  "web/public/identity/studio-32.png"]
        names += subprocess.check_output(
            ["git", "ls-tree", "-r", "--name-only", revision, "web/public/tutorials"], cwd=ROOT,
            text=True,
        ).splitlines()
        for name in names:
            path = root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(subprocess.check_output(["git", "show", revision+":"+name], cwd=ROOT))
        (root/"manager.revision").write_text(revision)
        with tarfile.open(out/f"Manager-{version}-linux.tar.gz", "w:gz") as archive:
            archive.add(root, arcname="Manager-"+version)
            archive.add(ROOT/"packaging/install-manager.sh", arcname="Manager-"+version+"/install-manager.sh")
        for name, (url, expected) in RUNTIMES.items():
            source = out/name
            if not source.exists():
                subprocess.run(["curl", "-fsSL", url, "-o", source], check=True)
            if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
                raise ValueError("Unexpected digest for " + name)
            shutil.unpack_archive(source, root/"git" if name == "git.zip" else root)
        (root/"node-v22.23.0-win-x64").rename(root/"runtime")
        shutil.make_archive(str(stage/"runtime"), "zip", root)
        remove = stage/"remove.nsh"
        with remove.open("w") as f:
            for path in sorted(root.rglob("*"), reverse=True):
                rel = str(path.relative_to(root)).replace("/", "\\").replace("$", "$$")
                print('RMDir' if path.is_dir() else 'Delete', '"$INSTDIR\\'+rel+'"', file=f)
        subprocess.run(["makensis", "-V2", f"-DOUTPUT={out}/Manager-{version}.exe",
                        f"-DVERSION={version}", f"-DPAYLOAD={root}", f"-DREMOVE={remove}",
                        ROOT/"packaging/manager.nsi"], check=True)


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
