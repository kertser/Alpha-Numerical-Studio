"""Exercise private key bootstrap and renewal through a cached TUF client."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.serialization import load_pem_private_key
from securesystemslib.signer import CryptoSigner
from tuf.api import exceptions
from tuf.api.metadata import Metadata
from tuf.ngclient import Updater
from tuf.ngclient.fetcher import FetcherInterface

from bootstrap_preview import bootstrap
from sign_preview import ONLINE_ROLES, PREFIX, asset_name, package_names, prepare


class LocalAssets(FetcherInterface):
    def __init__(self, *channels):
        self.channels = channels

    def _fetch(self, url):
        path = asset_name(urlsplit(url).path.strip("/"))
        for directory in self.channels:
            candidate = directory/path
            if candidate.is_file():
                yield candidate.read_bytes()
                return
        raise exceptions.DownloadHTTPError("Unknown asset", 404)


class PreviewSigning(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.keys = self.work/"private"
        self.password = b"disposable test passphrase"
        self.fingerprint = bootstrap(self.keys, self.password)
        self.root = self.keys/"preview-root.json"
        self.payload = (self.keys/"github-preview-signing-keys.json").read_text()
        self.writer = lambda **kw: patch.dict(os.environ, {"PREVIEW_SIGNING_KEYS": self.payload}, **kw)

    def test_bootstrap(self):
        self.assertEqual(stat.S_IMODE(self.keys.stat().st_mode), 0o700)
        self.assertTrue(all(stat.S_IMODE(path.stat().st_mode) == 0o600 for path in self.keys.iterdir()))
        self.assertEqual(hashlib.sha256(self.root.read_bytes()).hexdigest(), self.fingerprint)
        self.assertEqual((self.keys/"preview-root.sha256").read_text().strip(), self.fingerprint)
        root = Metadata.from_file(str(self.root))
        root.signed.verify_delegate("root", root.signed_bytes, root.signatures)
        offline = (self.keys/"offline-root.pem").read_bytes()
        with self.assertRaises(TypeError):
            load_pem_private_key(offline, password=None)
        offline_id = CryptoSigner(load_pem_private_key(offline, self.password)).public_key.keyid
        self.assertEqual(root.signed.roles["root"].keyids, [offline_id])
        keys = json.loads(self.payload)
        self.assertEqual(set(keys), set(ONLINE_ROLES))
        online_ids = [CryptoSigner(load_pem_private_key(keys[role][0].encode(), None)).public_key.keyid
                      for role in ONLINE_ROLES]
        self.assertEqual(len(set([offline_id, *online_ids])), 4)
        with self.assertRaises(FileExistsError):
            bootstrap(self.keys, self.password)

    def test_publish_and_refresh(self):
        revision = "c"*40
        packages = self.work/"packages"
        packages.mkdir()
        entries = {}
        for platform, name in package_names(revision).items():
            raw = platform.encode()
            (packages/name).write_bytes(raw)
            entries[platform] = {"name": name, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
        (packages/"review-set.json").write_text(json.dumps({
            "schema": 1, "channel": "preview", "revision": revision,
            "service_protocol": "p3b2-owner-v1", "packages": entries, "release_notes": "Test build",
        }))

        initial, refreshed = self.work/"initial", self.work/"renewed"
        now = datetime.now(timezone.utc)
        with self.writer():
            prepare(initial, 10, self.root, directory=packages, revision=revision, now=now)
        first_channel = initial/"channel"
        previous = self.work/"previous"
        previous.mkdir()
        for name in ("timestamp.json", "10.snapshot.json", "10.targets.json"):
            (previous/name).write_bytes((first_channel/asset_name("metadata/"+name)).read_bytes())
        cache = self.work/"cache"
        cache.mkdir()

        def client(*channels, bootstrap_bytes=None):
            return Updater(str(cache), "https://preview.test/metadata/", fetcher=LocalAssets(*channels),
                           bootstrap=bootstrap_bytes)

        original = client(first_channel, bootstrap_bytes=self.root.read_bytes())
        original.refresh()
        logical = PREFIX + revision + "/" + entries["linux-manager-x64"]["name"]
        info = original.get_targetinfo(logical)
        self.assertEqual(info.hashes["sha256"], entries["linux-manager-x64"]["sha256"])
        installed = self.work/"installed"
        original.download_target(info, str(installed), "https://preview.test/targets/")
        self.assertEqual(installed.read_bytes(), b"linux-manager-x64")

        with self.writer():
            prepare(refreshed, 11, self.root, previous=previous, now=now + timedelta(days=4))
        second_channel = refreshed/"channel"
        self.assertFalse((refreshed/"bootstrap").exists())
        self.assertEqual(sum(path.name.startswith("tuf-targets") for path in second_channel.iterdir()), 0)
        self.assertEqual(len(json.loads((refreshed/"retained-assets.json").read_text())), 5)
        renewed = client(second_channel, first_channel)
        renewed.refresh()
        self.assertEqual(renewed.get_targetinfo(logical).to_dict(), info.to_dict())
        expiry = Metadata.from_file(str(second_channel/asset_name("metadata/timestamp.json"))).signed.expires
        self.assertGreater(expiry, now + timedelta(days=10))

        with self.writer(), self.assertRaisesRegex(ValueError, "strictly increase"):
            prepare(self.work/"old", 10, self.root, previous=previous)
        original_targets = (previous/"10.targets.json").read_bytes()
        (previous/"10.targets.json").write_bytes(original_targets + b" ")
        with self.writer(), self.assertRaises(exceptions.LengthOrHashMismatchError):
            prepare(self.work/"tampered", 12, self.root, previous=previous)
        with patch.dict(os.environ, {"PREVIEW_SIGNING_KEYS": "{}"}), self.assertRaisesRegex(ValueError, "unauthorized"):
            prepare(self.work/"unauthorized", 12, self.root, previous=previous)


if __name__ == "__main__":
    unittest.main()
