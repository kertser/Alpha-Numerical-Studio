"""Regenerate the versioned wire contracts and narrow capability projection."""
import argparse
import json
from pathlib import Path

from studio.engineering import contracts as c
from tools.capability_ledger import load_capabilities

HERE = Path(__file__).resolve().parent


def generate():
    all_defs = {}
    for model in (c.COMMAND, c.Artifact, c.Event, c.Evidence, c.CadSnapshot, c.CadBuild, c.CadLibrary, c.CadEvaluation, c.CadActivity,
                  c.NativeField, c.MeshTopology):
        spec = model.json_schema() if model is c.COMMAND else model.model_json_schema()
        all_defs.update(spec.pop("$defs", {}))
        name = "Command" if model is c.COMMAND else model.__name__
        all_defs[name] = dict(spec, title=name)
    bundle = {"$schema": "https://json-schema.org/draft/2020-12/schema", "title": "Engineering",
              "oneOf": [{"$ref": "#/$defs/"+t} for t in ("Command", "Artifact", "Event", "Evidence", "CadSnapshot", "CadBuild", "CadLibrary", "CadEvaluation", "CadActivity", "NativeField", "MeshTopology")],
              "$defs": all_defs}
    yield HERE/"contracts.json", bundle
    schemas = json.loads(json.dumps(all_defs).replace("#/$defs/", "#/components/schemas/"))
    paths = {}
    for action, kind in (("session", None), ("command", "Command"), ("artifact", "Artifact")):
        req = {"$ref": "#/components/schemas/"+kind} if kind else {"type": "object", "maxProperties": 0}
        content = {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}} if (
            action == "artifact") else {"application/json": {"schema": {"type": "object"}}}
        paths["/v1/"+action] = {"post": {
            "operationId": action, "security": [{"bearer": [], **({"csrf": []} if kind else {})}],
            "requestBody": {"required": True, "content": {"application/json": {"schema": req}}},
            "responses": {"200": {"description": "Operation result", "content": content},
                          "default": {"description": "Rejected. See error and details."}}}}
    yield HERE/"openapi.json", {"openapi": "3.1.0", "info": {"title": "Studio engineering preview", "version": "1"},
        "paths": paths, "components": {"schemas": schemas, "securitySchemes": {
            "bearer": {"type": "http", "scheme": "bearer"},
            "csrf": {"type": "apiKey", "in": "header", "name": "X-Studio-CSRF"}}}}
    ledger = load_capabilities()["capabilities"]
    projection = {item["id"]: [b for b in item["backends"] if b["name"].startswith("Elmer ")]
                  for item in ledger if item["id"] in ("ec", "ht")}
    yield HERE.parents[1]/"studio/engineering/ledger.json", projection


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for path, obj in generate():
        text = json.dumps(obj, indent=2, sort_keys=True)+"\n"
        if args.check:
            if path.read_text() != text:
                raise SystemExit(f"Stale projection {path.name}")
        else:
            path.write_text(text)
