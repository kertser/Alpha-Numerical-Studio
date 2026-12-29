"""Create one dedicated Preview trust root and its GitHub signing payload locally."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from getpass import getpass
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import BestAvailableEncryption, Encoding, NoEncryption, PrivateFormat
from securesystemslib.signer import CryptoSigner
from tuf.api.metadata import Metadata, Root

from sign_preview import ONLINE_ROLES


def private_write(path, data):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(path, flags, 0o600), "wb") as stream:
        stream.write(data)


def bootstrap(destination, password):
    if os.name != "posix":
        raise ValueError("Run the bootstrap on a trusted POSIX workstation.")
    if len(password) < 16:
        raise ValueError("Use an offline root passphrase of at least 16 characters.")
    destination = destination.expanduser().absolute()
    ancestor = next(path for path in destination.parents if path.is_dir())
    git = subprocess.run(["git", "-C", ancestor, "rev-parse", "--git-dir"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if git.returncode == 0:
        raise ValueError("Choose a private destination outside Git repositories.")
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    destination.mkdir(mode=0o700)  # Refuse existing directories, including symlinks.
    roles = ("root", *ONLINE_ROLES)
    private = {role: Ed25519PrivateKey.generate() for role in roles}
    signers = {role: CryptoSigner(key) for role, key in private.items()}
    root = Root(version=1, expires=datetime.now(timezone.utc) + timedelta(days=365),
                consistent_snapshot=True, unrecognized_fields={"studio_channel": "preview"})
    for role, signer in signers.items():
        root.add_key(signer.public_key, role)
    public = Metadata(root)
    public.sign(signers["root"])
    root.verify_delegate("root", public.signed_bytes, public.signatures)

    def encode(role, encryption):
        return private[role].private_bytes(Encoding.PEM, PrivateFormat.PKCS8, encryption)

    raw = public.to_bytes()
    fingerprint = hashlib.sha256(raw).hexdigest()
    private_write(destination/"offline-root.pem", encode("root", BestAvailableEncryption(password)))
    online = {role: [encode(role, NoEncryption()).decode("ascii")] for role in ONLINE_ROLES}
    private_write(destination/"github-preview-signing-keys.json", json.dumps(online).encode("utf-8") + b"\n")
    private_write(destination/"preview-root.json", raw)
    private_write(destination/"preview-root.sha256", (fingerprint + "\n").encode("ascii"))
    return fingerprint


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path, help="New private directory outside Git repositories")
    args = cli.parse_args()
    if not sys.stdin.isatty():
        cli.error("Use an interactive terminal for the offline root passphrase.")
    try:
        password = getpass("Offline Preview root passphrase: ")
        if password != getpass("Confirm offline Preview root passphrase: "):
            cli.error("Passphrases differ.")
        fingerprint = bootstrap(args.destination, password.encode("utf-8"))
    except (OSError, ValueError) as exc:
        cli.error(str(exc))
    print("Public Preview root SHA-256 " + fingerprint)


if __name__ == "__main__":
    main()
