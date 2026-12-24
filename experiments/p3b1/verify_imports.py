"""Write the measured record only after every native and service import check passes."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .test_imports import CASES, verify


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    records = []
    for case in CASES:
        with TemporaryDirectory() as tmp:
            records.append(verify(Path(tmp), *case))
    with args.report.open("x") as file:
        json.dump(records, file, indent=2)
        file.write("\n")
