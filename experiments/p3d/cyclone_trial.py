"""Reproduce the cyclone lesson or its refinement and regenerate the preview."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import mkdtemp

from experiments.p3b2.test_science import Author, run_job
from experiments.p3d.test_engineering_tutorials import verify_cyclone
from experiments.p3d.tutorial_preview import render
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service
from tools.tutorial_models import author


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--refine", action="store_true")
    parser.add_argument("--thumbnails", type=Path)
    args = parser.parse_args()
    root = Path(mkdtemp(prefix="p3d-cyclone-")) / "cyclone"
    print(root, flush=True)
    with Service.blank(root) as service:
        author(service, "cyclone")
        editor = Author(service)
        view = editor.science()
        if args.refine:
            editor.edit("configure-trace", release=None)
            size = next(row for row in view["rows"] if row["kind"] == "mesh.size")
            editor.edit("assign", kind="mesh.size", node=size["node"], build=view["build"], numbers=[],
                        fields=dict(hmax="2.1[mm]", hmin="0.8[mm]", hcurve="0.38"))
        mesh = run_job(editor, "generate-mesh", component=view["component"])
        print(mesh["result"]["stats"], flush=True)
        job = run_job(editor, "compute", study=view["study"], mesh=mesh["run"])
        verify_cyclone(editor, job, verify_particles=not args.refine)
        if args.thumbnails:
            source = job["result"]["source"]
            ref = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            with solution_archive(service.artifact(ref), source) as solution:
                render("cyclone", Path(solution.frames[0].file).parent, args.thumbnails)
