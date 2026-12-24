"""Compare the closed, browser-authored busbar workspace with a fresh native model."""
import argparse
import json
from pathlib import Path

import numpy as np

from studio.engineering.service import Service
from studio.engineering.contracts import digest
from .test_cad import compare
from .test_model import Editor


def verify(root):
    with Service(root) as writer:
        edit = Editor(writer)
        first = edit.call("revision", revision=1)
        assert not any(n["kind"] == "component" for n in first["nodes"])
        shape = edit.build()
        compare(edit, shape)
        entities = shape["entities"]
        result = entities["domain"]
        box = np.array([e["bounds"] for e in result])
        with writer.tx(False) as db:
            history = [json.loads(r[0]).get("op") for r in db.execute(
                "SELECT decision FROM revisions WHERE rev > 1 ORDER BY rev")]
        assert history == ["component", "parameters"] + ["insert"]*14 + ["selection"]
        assert shape["mappings"]["Body"] == [dict(previous=1, number=1, status="unchanged")]
        return dict(kernel=shape["kernel"], project=writer.project, revision=edit.base, history=history,
                    units=shape["unit"], topology=shape["topology"], signatures=digest({
                        k: [i["signature"] for i in v] for k, v in entities.items()}),
                    counts={k: len(v) for k, v in entities.items()},
                    bounds=np.r_[box[:, :3].min(axis=0), box[:, 3:].max(axis=0)].tolist(),
                    frames={tag: shape["frames"][ref] for tag, ref in edit.ids.items() if ref in shape["frames"]},
                    volumes_m3=[x["measure"] for x in result],
                    boundary_areas_m2=[x["measure"] for x in entities["boundary"]],
                    contacts=[7, 14, 43], mappings=shape["mappings"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    print(json.dumps(verify(parser.parse_args().workspace), indent=2))
