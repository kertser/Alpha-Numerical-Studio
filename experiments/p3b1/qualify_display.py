"""Exercise the browser projection on fresh native inventories, without a display server."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from .test_model import Editor, Service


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
    return [pair, triple, bore]


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        subprocess.run(["node", "--experimental-strip-types", "web/qualify-display.mjs"],
                       input=json.dumps(fixtures(Path(root))), text=True, check=True)
