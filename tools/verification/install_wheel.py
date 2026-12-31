"""Install the CI wheel and check that its isolated import came from the wheel."""
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[2]
wheel, = (root / "dist").glob("alpha_numerical_studio-*.whl")
subprocess.run([sys.executable, "-m", "pip", "install", "--force-reinstall", "--no-deps", str(wheel)], check=True)

with TemporaryDirectory() as scratch:
    subprocess.run([sys.executable, "-I", "-c", """
import importlib.metadata as metadata
import json
import sysconfig
from pathlib import Path

import studio

dist = metadata.distribution("alpha-numerical-studio")
assert "archive_info" in json.loads(dist.read_text("direct_url.json"))
package = Path(studio.__file__).resolve()
assert package.is_relative_to(Path(sysconfig.get_path("purelib")).resolve()), package
assert package == dist.locate_file("studio/__init__.py").resolve()
assert metadata.packages_distributions()["studio"] == [dist.metadata["Name"]]
assert (package.parent / "brand.webp").is_file()
assert (package.parent / "identity/studio.ico").is_file()
assert (package.parent / "identity/studio.png").is_file()
assert (package.parent / "core" / "optical_kernel.cpp").is_file()
assert (package.parent / "core" / "solver_distributions.json").is_file()
assert (package.parent / "core" / "cad" / "capacitance_two_balls.step").is_file()
print(dist.version, package)
"""], cwd=scratch, check=True)
