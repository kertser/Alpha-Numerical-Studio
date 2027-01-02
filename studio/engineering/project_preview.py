"""Small raster previews of committed Workbench views."""
import base64
import io

from .contracts import Error, require
from .storage import load


WIDTH, HEIGHT = 176, 96
MAX_DATA = 45000


def write(service, revision, encoded):
    from PIL import Image

    try:
        raw = base64.b64decode(encoded, validate=True)
        require(len(raw) <= MAX_DATA, "thumbnail-limit")
        with Image.open(io.BytesIO(raw)) as image:
            require(image.format == "PNG" and image.size == (WIDTH, HEIGHT), "invalid-thumbnail")
            output = io.BytesIO()
            image.convert("RGB").save(output, format="PNG")
            sanitized = output.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise Error("invalid-thumbnail") from exc
    require(len(sanitized) <= MAX_DATA, "thumbnail-limit")
    with service.tx() as db:
        head, _ = load(db)
        require(head == revision, "stale", head=head)
        db.execute("CREATE TABLE IF NOT EXISTS workbench_thumbnail "
                   "(id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, png BLOB NOT NULL)")
        db.execute("INSERT INTO workbench_thumbnail VALUES(1,?,?) ON CONFLICT(id) "
                   "DO UPDATE SET revision=excluded.revision,png=excluded.png", (revision, sanitized))
    return dict(revision=revision)


def read(db):
    exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='workbench_thumbnail'").fetchone()
    if not exists:
        return None
    row = db.execute("SELECT revision,png FROM workbench_thumbnail WHERE length(png)<=?", (MAX_DATA,)).fetchone()
    if row and isinstance(row["png"], bytes):
        return dict(revision=row["revision"], png=base64.b64encode(row["png"]).decode("ascii"))
    return None
