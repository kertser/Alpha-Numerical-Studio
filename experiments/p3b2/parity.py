"""Reopen a completed browser replay through the trusted Python and CLI adapters."""
import json
from pathlib import Path
import subprocess
import sys

from studio.engineering.contracts import decode, digest, encode
from studio.engineering.service import Service

from .qualify import normalized
from .test_science import Author


def inspect(project):
    with Service(project) as service:
        a = Author(service)
        view = a.science()
        assert view["ready"] and not view["diagnostics"]
        address = dict(version=1, project=service.project)
        queries = [dict(**address, op="science", base=a.base)]
        queries.extend(dict(**address, op="run", run=r["run"]) for r in view["runs"])
        expected = [service.execute(query) for query in queries]
    cli = subprocess.run([sys.executable, "-m", "studio.engineering", str(project)],
                         input="".join(encode(q)+"\n" for q in queries), text=True,
                         check=True, capture_output=True, timeout=90)
    hello, *actual = map(decode, cli.stdout.splitlines())
    assert hello == address and actual == expected
    attempts = []
    for row in actual[1:]:
        assert row["status"] == "completed"
        result = row["result"]
        record = dict(op=row["intent"]["op"], revision=row["revision"], run=row["run"],
                      historical=row["historical"], receipt=digest(row))
        if record["op"] == "solve":
            assert result["convergence"] == "converged" and not result["diagnostics"]
            record.update(deck=digest(normalized(result["deck"])), source=result["source"], values=result["values"])
        else:
            record.update(artifact=result["artifact"], stats=result["stats"])
        attempts.append(record)
    assert attempts and attempts[0]["op"] == "solve"
    return dict(project=address["project"], revision=a.base, inspected=digest(view),
                identical_responses=len(actual), attempts=attempts)


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1])), indent=2))
