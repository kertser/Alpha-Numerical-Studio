"""TUF repository access for authenticated update manifests and artifact bytes."""
from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from securesystemslib.signer import CryptoSigner
from tuf.api import exceptions
from tuf.api.metadata import Metadata, Root
from tuf.ngclient import Updater, UpdaterConfig
from tuf.ngclient.fetcher import FetcherInterface

from .solver_storage import CHUNK, FileLock, atomic_json, relative_parts

CHANNELS = ("stable", "preview", "development")
COMPONENTS = ("application", "solver", "documentation", "libraries")
DIGEST = re.compile(r"[0-9a-f]{64}")
MANIFEST_LIMIT = 256 * 1024
TARGET_LIMIT = 4 * 2**30
PREVIEW_CHANNEL = "preview"
PREVIEW_PREFIX = "channels/preview/review-set/"


def preview_package_names(revision):
    build = revision[:12]
    return {
        "linux-manager-x64": f"Manager-{build}-linux.tar.gz",
        "windows-manager-slot-x64": f"Manager-{build}-windows-slot.zip",
        "windows-manager-x64": f"Manager-{build}.exe",
        "linux-service-x64": f"Studio-Server-{build}-linux.tar.gz",
    }


class UpdateError(RuntimeError):
    """A trust, compatibility, download or deployment failure."""


class UpdateCancelled(UpdateError):
    """An update operation was cancelled before publication."""


def cancelled(cancel):
    if cancel():
        raise UpdateCancelled("Update cancelled.")


def named(value, allowed, label):
    if value not in allowed:
        raise UpdateError(f"Unknown update {label}: {value!r}")
    return value


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


GITHUB_SOURCE = "github:kertser/Alpha-Numerical-Studio"
_GITHUB_REPO = re.compile(r"github:([a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+)")


def github_asset_name(path):
    """Flatten a repository path into a distinct GitHub release asset name."""
    parts = relative_parts(path)
    if not all(re.fullmatch(r"[A-Za-z0-9._-]+", part) for part in parts):
        raise UpdateError("The update repository uses an invalid asset path.")
    name = "tuf-" + "_s".join(part.replace("_", "_u") for part in parts)
    if len(name) > 240:
        raise UpdateError("The update asset name is too long.")
    return name


class GitHubAssets:
    """Transport for versioned TUF metadata and payloads. Trust remains in Repository."""

    def __init__(self, source, channel, *, build=None):
        match = _GITHUB_REPO.fullmatch(source)
        if not match or match[1].split("/")[-1] in (".", ".."):
            raise UpdateError("Use github:owner/repository for a GitHub update source.")
        self.repo = "https://api.github.com/repos/" + match[1]
        if build is not None and not re.fullmatch(r"[0-9a-f]{40}", build):
            raise UpdateError("A Preview bootstrap requires an exact build revision.")
        self.tag = "studio-preview-" + build if build is not None else "studio-updates-" + channel
        self.opener = urllib.request.build_opener(_NoRedirect())
        self.assets = None
        # Read a token only for the configured product repository. Never forward
        # it to redirects or to a user-supplied repository.
        self.token = os.environ.get("STUDIO_GITHUB_UPDATE_TOKEN") if source == GITHUB_SOURCE else None

    def request(self, path, accept):
        headers = {"User-Agent": "AlphaNumericalStudio-Updates", "Accept": accept}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        return self.opener.open(urllib.request.Request(self.repo + path, headers=headers), timeout=15)

    def open(self, path):
        return self.open_asset(github_asset_name(path))

    def open_asset(self, name):
        if not re.fullmatch(r"[A-Za-z0-9._-]+", name):
            raise UpdateError("Invalid GitHub release asset name.")
        if self.assets is None:
            with self.request("/releases/tags/" + self.tag, "application/vnd.github+json") as stream:
                raw = stream.read(2 * 1024**2 + 1)
            if len(raw) > 2 * 1024**2:
                raise UpdateError("The GitHub release index exceeds the supported size.")
            try:
                release = json.loads(raw)
                if release["tag_name"] != self.tag or release["draft"]:
                    raise ValueError("The selected release is not a published update channel.")
                self.assets = {a["name"]: a["id"] for a in release["assets"]
                               if type(a["id"]) is int and a["id"] > 0 and a["state"] == "uploaded"}
            except (KeyError, TypeError, ValueError) as exc:
                raise UpdateError("Invalid GitHub release index.") from exc
        asset = self.assets.get(name)
        if asset is None:
            raise FileNotFoundError(name)
        try:
            return self.request(f"/releases/assets/{asset}", "application/octet-stream")
        except urllib.error.HTTPError as exc:
            if exc.code != 302:
                raise
            destination = exc.headers.get("Location", "")
            exc.close()
            parsed = urllib.parse.urlsplit(destination)
            if (parsed.scheme != "https" or parsed.netloc not in
                    ("release-assets.githubusercontent.com", "objects.githubusercontent.com")):
                raise UpdateError("GitHub redirected the update asset outside its download service.") from None
            # A signed object URL is sufficient here. In particular, do not copy
            # credentials from the API request to the object storage host.
            return self.opener.open(urllib.request.Request(destination), timeout=15)


class Mirror(FetcherInterface):
    """TUF transport for an offline mirror, GitHub releases or a development HTTPS source."""

    def __init__(self, source, channel, cancel):
        source = str(source)
        self.cancel = cancel
        self.progress = None
        self.total = 0
        self.github = None
        if source.startswith("github:"):
            self.github = GitHubAssets(source, channel)
            self.local = None
            self.base = "https://github-updates.invalid/"
        elif source.startswith(("https://", "http://")):
            parsed = urllib.parse.urlsplit(source)
            if (channel != "development" or parsed.scheme != "https" or not parsed.hostname
                    or parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment):
                raise UpdateError("Network sources require an explicit development-channel HTTPS mirror.")
            self.local = None
            self.base = source.rstrip("/") + "/"
            self.opener = urllib.request.build_opener(_NoRedirect())
        else:
            self.local = Path(source).expanduser().resolve()
            if not self.local.is_dir():
                raise UpdateError(f"Offline mirror does not exist: {self.local}")
            self.base = "https://offline.invalid/"

    def _fetch(self, url):
        cancelled(self.cancel)
        if not url.startswith(self.base):
            raise UpdateError("TUF request leaves the selected mirror.")
        try:
            if self.github is not None:
                requested = urllib.parse.unquote(url[len(self.base):])
                stream = self.github.open(requested)
            elif self.local is not None:
                requested = urllib.parse.unquote(url[len(self.base):])
                path = self.local.joinpath(*relative_parts(requested)).resolve()
                if not path.is_relative_to(self.local):
                    raise UpdateError("Offline mirror entry leaves the selected directory.")
                stream = path.open("rb")
            else:
                stream = self.opener.open(urllib.request.Request(
                    url, headers={"User-Agent": "AlphaNumericalStudio-Updates"}), timeout=15)
        except FileNotFoundError as exc:
            raise exceptions.DownloadHTTPError("Offline mirror entry not found", 404) from exc
        except urllib.error.HTTPError as exc:
            raise exceptions.DownloadHTTPError(str(exc), exc.code) from exc
        with stream:
            done = 0
            while chunk := stream.read(CHUNK):
                cancelled(self.cancel)
                done += len(chunk)
                if self.progress is not None:
                    self.progress(done, self.total)
                yield chunk
            cancelled(self.cancel)


def validate_verifier():
    """Exercise the packaged Ed25519 backend with an ephemeral key."""
    signer = CryptoSigner.generate_ed25519()
    payload = b"Alpha-Numerical Studio update verifier"
    signer.public_key.verify_signature(signer.sign(payload), payload)
    return True


def enroll(root: Path, channel, bootstrap, fingerprint):
    """Enroll one out-of-band trust root. Subsequent root rotation belongs to TUF."""
    named(channel, CHANNELS, "channel")
    raw = Path(bootstrap).read_bytes()
    if len(raw) > MANIFEST_LIMIT or not DIGEST.fullmatch(fingerprint) or hashlib.sha256(raw).hexdigest() != fingerprint:
        raise UpdateError("Bootstrap root SHA-256 does not match the operator fingerprint.")
    try:
        metadata = Metadata.from_bytes(raw)
        if not isinstance(metadata.signed, Root):
            raise ValueError("expected TUF root metadata")
        metadata.signed.verify_delegate("root", metadata.signed_bytes, metadata.signatures)
    except (ValueError, TypeError, exceptions.RepositoryError) as exc:
        raise UpdateError(f"Invalid TUF bootstrap root: {exc}") from exc
    cache = root / "trust" / channel
    cached = cache / "metadata"
    cached.mkdir(parents=True, exist_ok=True)
    marker = cache / "enrolled.json"
    with FileLock(cache / ".lock", wait=10):
        if marker.exists():
            raise UpdateError("This channel already has a trust root. Rotate its keys through TUF root metadata.")
        atomic_json(cached / "root.json", json.loads(raw))
        # ngclient can be interrupted between removing and recreating root.json.
        # An independently enrolled anchor lets it recover via its root history.
        bootstrap_copy = cache / "bootstrap.json"
        temp = cache / ".bootstrap.incomplete"
        temp.write_bytes(raw)
        temp.replace(bootstrap_copy)
        atomic_json(marker, {"schema": 1, "bootstrap_sha256": fingerprint, "channel": channel})
    return {"channel": channel, "bootstrap_sha256": fingerprint}


class Repository:
    """One refresh under the channel lock. No trust is taken from the update mirror."""

    def __init__(self, root: Path, channel, source, cancel):
        self.cache = root / "trust" / named(channel, CHANNELS, "channel")
        self.mirror = Mirror(source, channel, cancel)
        self.channel = channel

    def __enter__(self):
        if not (self.cache / "enrolled.json").is_file():
            raise UpdateError(f"No trust root is enrolled for the {self.channel} channel.")
        self.lock = FileLock(self.cache / ".lock", wait=20, cancel=self.mirror.cancel)
        self.lock.__enter__()
        try:
            metadata_dir = self.cache / "metadata"
            bootstrap = None
            if not (metadata_dir / "root.json").is_file():
                bootstrap = (self.cache / "bootstrap.json").read_bytes()
                if hashlib.sha256(bootstrap).hexdigest() != json.loads(
                        (self.cache / "enrolled.json").read_text(encoding="utf-8"))["bootstrap_sha256"]:
                    raise UpdateError("The enrolled bootstrap root no longer matches its saved fingerprint.")
            self.updater = Updater(
                str(metadata_dir), self.mirror.base + "metadata/",
                target_base_url=self.mirror.base + "targets/", fetcher=self.mirror,
                config=UpdaterConfig(), bootstrap=bootstrap)
            self.updater.refresh()
        except BaseException:
            self.lock.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, *exc):
        self.lock.__exit__(*exc)

    def target(self, path):
        if not path.startswith(f"channels/{self.channel}/") or "/".join(relative_parts(path)) != path:
            raise UpdateError("The target is outside the selected channel.")
        result = self.updater.get_targetinfo(path)
        if result is None:
            raise UpdateError(f"Signed target is unavailable: {path}")
        return result

    def download(self, info, path, *, limit=TARGET_LIMIT, progress=None):
        if info.length <= 0 or info.length > limit:
            raise UpdateError("Signed target size is outside the allowed update limit.")
        self.mirror.progress, self.mirror.total = progress, info.length
        try:
            self.updater.download_target(info, str(path))
        finally:
            self.mirror.progress = None
