"""Exercise the browser projection on fresh native inventories, without a display server."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from .test_model import Editor, Service, uid


def fixtures(directory):
    with Service.blank(directory/"overlap") as s:
        e = Editor(s)
        e.edit("component", dimension="3D")
        e.insert("block")
        e.insert("cylinder", x=".4", y=".5", z="-.4", r=".29", h="1.8")
        pair = e.build()
        e.insert("cone", x=".65", y=".5", z="-.3", h="1.5", r=".33", rtop=".14")
        triple = e.build()
    with Service.blank(directory/"bore") as s:
        e = Editor(s)
        e.edit("component", dimension="3D")
        base = e.insert("block")
        tool = e.insert("cylinder", x=".4", y=".5", z="-.4", r=".29", h="1.8")
        e.insert("difference", input=[base], tools=[tool])
        bore = e.build()
    with Service.blank(directory/"history") as s:
        e = Editor(s)
        e.edit("component", dimension="3D")
        e.edit("parameters", rows=[dict(name="width", expr="1[m]")])
        first = e.insert("block", w="width")
        second = e.insert("block", x="3")
        initial = e.build()
        e.edit("parameters", rows=[dict(name="width", expr="2[m]")])
        changed = e.build()
        e.call("undo", base=e.base, key=uid())
        e.refresh()
        undone = e.build()
        e.edit("reorder", node=second, anchor=first, side="before")
        reordered = e.build()
        e.edit("delete", node=first)
        replacement = e.insert("block", w="width")
        assert replacement != first
        reused = e.build()
    return [pair, triple, bore, initial, changed, undone, reordered, reused]


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        subprocess.run(["node", "--experimental-strip-types", "web/qualify-display.mjs"],
                       input=json.dumps(fixtures(Path(root))), text=True, check=True)
