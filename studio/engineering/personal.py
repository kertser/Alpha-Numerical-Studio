"""Append-only, owner-local material collections. Saved projects never read this store."""
from contextlib import closing
import math
from pathlib import Path
import re
import sqlite3

from .contracts import decode, encode, require
from .science import PROPS
from .optical import medium_loss_record, medium_scattering_record


def validate(entries):
    names = set()
    for card in entries:
        name = card.name.strip().casefold()
        require(name and name not in names and card.citation.strip() and (card.properties or card.index_nm), "invalid-card")
        names.add(name)
        if card.index_nm:
            require(all(a[0] < b[0] for a, b in zip(card.index_nm, card.index_nm[1:])),
                    "increasing-wavelengths")
        if card.medium_loss or card.medium_scattering:
            require(card.index_nm is not None, "invalid-optical-index")
            ranges = [card.index_nm]
            if card.medium_loss:
                ranges.append(medium_loss_record(card.medium_loss)["samples_nm"])
            if card.medium_scattering:
                ranges.append(medium_scattering_record(card.medium_scattering)["samples_nm"])
            require(max(rows[0][0] for rows in ranges) <= min(rows[-1][0] for rows in ranges),
                    "optical-material-range")
        for key, text in card.properties.items():
            require(key in PROPS["material"] and
                    re.fullmatch(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", text), "invalid-property")
            v = float(text)
            require(math.isfinite(v) and abs(v) <= 1e12 and
                    (-1 < v < .5 if key == "nu" else 0 <= v <= 1 if key == "eps" else key == "alpha" or v > 0),
                    "invalid-property")


def library(cmd):
    root = Path.home()/".alpha-numerical-studio"/"personal-materials"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root/"library.sqlite"
    require(not root.is_symlink() and not path.is_symlink(), "invalid-library")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS versions (revision INTEGER PRIMARY KEY, cards TEXT NOT NULL)")
        if cmd.op == "save-materials":
            validate(cmd.cards)
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT coalesce(max(revision),0) FROM versions").fetchone()[0]
            data = encode([c.model_dump(exclude_none=True) for c in cmd.cards])
            if current == cmd.previous+1 and db.execute(
                    "SELECT cards FROM versions WHERE revision=?", (current,)).fetchone()[0] == data:
                return dict(revision=current)
            require(current == cmd.previous, "library-changed")
            db.execute("INSERT INTO versions VALUES (?,?)", (current+1, data))
            return dict(revision=current+1)
        row = db.execute("SELECT revision,cards FROM versions WHERE revision=coalesce(?,(SELECT max(revision) FROM versions))",
                         (cmd.revision,)).fetchone()
        require(row or cmd.revision is None, "unknown-library-version")
        return dict(revision=row[0], cards=decode(row[1])) if row else dict(revision=0, cards=[])
