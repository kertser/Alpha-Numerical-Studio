"""Build unsigned private review installers from a committed tree. No TUF changes."""
import base64
import hashlib
import json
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
    "node-linux.tar.xz": ("https://nodejs.org/dist/v22.23.0/node-v22.23.0-linux-x64.tar.xz",
                          "14d7de44f235534799f8b171a4050d9a6a4bc99c87e053a25d3d54afa580aa20"),
    "node.zip": ("https://nodejs.org/dist/v22.23.0/node-v22.23.0-win-x64.zip",
                 "425a5bd68cc95e8eb16bcccd0a75081b48983fc6a26f67126bd4d6c7198231e8"),
}


def runtime_archive(out, name):
    url, expected = RUNTIMES[name]
    source = out/name
    if not source.exists():
        subprocess.run(["curl", "-fsSL", "--retry", "3", url, "-o", source], check=True)
    with source.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Unexpected digest for " + name)
    return source


def build_service(root, out, revision):
    bundle = out/f"Studio-Server-{revision[:12]}-linux.tar.gz"
    source = root/"source.tar"
    with source.open("wb") as stream:
        subprocess.run(["git", "archive", revision, "studio", "tools", "web", "review-studio.sh", "LICENSE",
                        "NOTICE.md"], cwd=ROOT, stdout=stream, check=True)
    with tarfile.open(source) as tracked, tarfile.open(bundle, "w:gz", compresslevel=3) as archive:
        for member in tracked:
            # Git embeds an archive-wide revision header. The service uses its own marker.
            member.pax_headers = {}
            archive.addfile(member, tracked.extractfile(member) if member.isfile() else None)
        for path in ("web/dist", ".cache/vtk.tar.gz"):
            archive.add(ROOT/path, arcname=path)
        archive.add(out/"wheelhouse", arcname="wheelhouse")
        marker = root/"service.revision"
        marker.write_text(revision+"\n", encoding="ascii")
        archive.add(marker, arcname=marker.name)
    return bundle


def vendor_verifier(root, *, windows=False):
    names = {"tuf", "securesystemslib", "cryptography", "cffi", "urllib3", "pycparser"}
    pins = [line for line in (ROOT/"web/review-linux.txt").read_text().splitlines()
            if line.split("==", 1)[0].lower() in names]
    if len(pins) != len(names):
        raise ValueError("The Preview verifier requirements are incomplete.")
    target = ["--platform", "win_amd64", "--python-version", "3.12", "--implementation", "cp", "--abi", "cp312"] if windows else []
    subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-deps",
                    "--only-binary=:all:", "--no-compile", "--target", str(root/"vendor"), *target, *pins],
                   check=True)


def write_removal_list(root, remove):
    with remove.open("w") as f:
        paths = sorted(root.rglob("*"))
        print("!ifdef CHECK_ONLY", file=f)
        for path in paths:
            if path.is_dir():
                rel = str(path.relative_to(root)).replace("/", "\\").replace("$", "$$")
                print('!insertmacro CheckRemovalDirectory "$INSTDIR\\'+rel+'"', file=f)
        print("!else", file=f)
        for path in reversed(paths):
            rel = str(path.relative_to(root)).replace("/", "\\").replace("$", "$$")
            print('RMDir' if path.is_dir() else 'Delete', '"$INSTDIR\\'+rel+'"', file=f)
        print("!endif", file=f)


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    version = revision[:12]
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp)
        service = build_service(stage, out, revision)
        root = stage/"manager"
        root.mkdir()
        names = ["tools/"+name+".py" for name in ("development", "dev_manager", "install_review_manager",
                 "install_review_service", "node_runtime", "start_manager", "tutorial_models", "review_updates",
                 "verify_manager_slot", "window_icon")]
        names += ["studio/__init__.py", "studio/core/__init__.py", "studio/core/update_repository.py",
                  "studio/core/solver_storage.py"]
        names += ["web/"+name+".mjs" for name in ("desktop", "launch", "remote")]
        names += ["LICENSE", "NOTICE.md", "studio/identity/studio.ico", "studio/identity/studio.png"]
        names += subprocess.check_output(
            ["git", "ls-tree", "-r", "--name-only", revision, "web/public/tutorials"], cwd=ROOT,
            text=True,
        ).splitlines()
        for name in names:
            path = root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(subprocess.check_output(["git", "show", revision+":"+name], cwd=ROOT))
        # An installed Linux launcher follows current/ across immutable slots, including older slots.
        alias = root/"web/public/identity/studio.svg"
        alias.parent.mkdir(parents=True, exist_ok=True)
        png = base64.b64encode((root/"studio/identity/studio.png").read_bytes()).decode("ascii")
        alias.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">'
                         '<image width="512" height="512" xmlns:xlink="http://www.w3.org/1999/xlink" '
                         f'xlink:href="data:image/png;base64,{png}"/></svg>\n', encoding="ascii")
        (root/"manager.revision").write_text(revision)
        with service.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        (root/"manager.bootstrap.json").write_text(json.dumps({
            "schema": 1, "revision": revision, "service": {
                "name": service.name, "bytes": service.stat().st_size, "sha256": checksum,
            },
        }), encoding="utf-8")
        for name in ("playwright", "playwright-core"):
            shutil.copytree(ROOT/"web/node_modules"/name, root/"web/node_modules"/name)
        shutil.unpack_archive(runtime_archive(out, "node-linux.tar.xz"), stage, "xztar")
        linux_node = stage/"node-v22.23.0-linux-x64"
        binary = root/"runtime/bin"
        binary.mkdir(parents=True)
        shutil.copy2(linux_node/"bin/node", binary/"node")
        shutil.copy2(linux_node/"LICENSE", root/"runtime/LICENSE")
        vendor_verifier(root)
        with tarfile.open(out/f"Manager-{version}-linux.tar.gz", "w:gz") as archive:
            archive.add(root, arcname="Manager-"+version)
            archive.add(ROOT/"packaging/install-manager.sh", arcname="Manager-"+version+"/install-manager.sh")
        shutil.rmtree(root/"runtime")
        shutil.rmtree(root/"vendor")
        for name in ("python.tar.gz", "git.zip", "node.zip"):
            shutil.unpack_archive(runtime_archive(out, name), root/"git" if name == "git.zip" else root)
        (root/"node-v22.23.0-win-x64").rename(root/"runtime")
        vendor_verifier(root, windows=True)
        shutil.make_archive(str(stage/"runtime"), "zip", root)
        shutil.copyfile(stage/"runtime.zip", out/f"Manager-{version}-windows-slot.zip")
        remove = stage/"remove.nsh"
        write_removal_list(root, remove)
        subprocess.run(["makensis", "-V2", f"-DOUTPUT={out}/Manager-{version}.exe",
                        f"-DVERSION={version}", f"-DPAYLOAD={root}", f"-DREMOVE={remove}",
                        ROOT/"packaging/manager.nsi"], check=True)


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
