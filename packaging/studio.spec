# Application-only PyInstaller onedir build. See packaging/build.py.
import os
import sys

import gmsh
from PyInstaller.utils.hooks import collect_data_files, copy_metadata

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
BUILD = os.environ["ALPHA_PACKAGE_BUILD"]
ICONS = os.path.join(BUILD, "icons")
sys.path.insert(0, ROOT)


# gmsh.py looks for its shared library next to itself; in the bundle that is the bundle root
binaries = [(gmsh.libpath, ".")]
datas = collect_data_files("pyvista")
datas += [(os.path.join(ROOT, "studio", "brand.webp"), "studio"),
          (os.path.join(ROOT, "studio", "identity"), os.path.join("studio", "identity")),
          (os.path.join(ROOT, "NOTICE.md"), ".")]
# Build on the target runner. Include the exact source for kernel_sha256 in saved results.
# PyInstaller examines the shared library for dependencies, including the OpenMP runtime.
core = os.path.join("studio", "core")
datas += [(os.path.join(ROOT, core, "solver_distributions.json"), core)]
datas += [(os.path.join(ROOT, core, "optical_kernel.cpp"), core), (os.path.join(ROOT, "LICENSE"), ".")]
if sys.platform in ("win32", "linux") or os.environ.get("CXX"):
    from studio.core import optical_native
    native = optical_native.build()
    binaries.append((str(native), core))
    if sys.platform == "win32":
        binaries += [(str(native.with_name(name)), core) for name in optical_native.WINDOWS_RUNTIME]
        notices = optical_native.compiler_path().parent.parent / "share" / "licenses"
        gpl_runtime = ("COPYING3", "COPYING.RUNTIME")
        for component, files in (("libgomp", gpl_runtime), ("libgcc", gpl_runtime),
                                 ("libstdc++", gpl_runtime), ("libwinpthread", ("COPYING",))):
            for name in files:
                notice = notices / component / name
                if notice.is_file():
                    datas.append((str(notice), f"licenses/{component}"))
                else:
                    print(f"Notice lookup for distribution review: {notice} not present")
    # Debian/Ubuntu builders ship the GCC runtime exception in the libgomp package notice.
    for notice in ("/usr/share/doc/libgomp1/copyright", "/usr/share/common-licenses/GPL-3"):
        if sys.platform.startswith("linux") and os.path.isfile(notice):
            datas.append((notice, "licenses/libgomp"))
else:
    print("Ray Optics unavailable in this package: set CXX to an OpenMP-capable GCC compiler to enable it.")
# the STEP file of the capacitance example; examples.py looks for it next to itself (studio/core/cad)
datas += [(os.path.join(ROOT, "studio", "core", "cad"), os.path.join("studio", "core", "cad"))]
# Build provenance and the app assets are independent of any solver installation.
datas += [(os.path.join(BUILD, ".commit"), "studio")]
from importlib.metadata import distributions
for dist in distributions():
    name = dist.metadata["Name"]
    if name.lower() not in {"pip", "pyinstaller", "pyinstaller-hooks-contrib", "altgraph", "pefile", "pywin32-ctypes"}:
        datas += copy_metadata(name)

a = Analysis(
    [os.path.join(SPECPATH, "launcher.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=["vtkmodules.all", "vtkmodules.util.numpy_support", "vtkmodules.qt.QVTKRenderWindowInteractor",
                   "pyvistaqt", "matplotlib.backends.backend_qtagg", "matplotlib.backends.backend_agg", "psutil"],
    excludes=["tkinter", "PyQt5", "PyQt6", "IPython", "pytest", "jupyter", "notebook",
              "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
              "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets"],
    noarchive=False,
)
if sys.platform.startswith("linux"):
    host_graphics = {"libGL.so.1", "libGLX.so.0", "libGLdispatch.so.0", "libEGL.so.1",
                     "libOpenGL.so.0", "libGLX_mesa.so.0", "libEGL_mesa.so.0", "libgbm.so.1",
                     "libdrm.so.2", "libglapi.so.0"}
    a.binaries = [item for item in a.binaries if os.path.basename(item[0]) not in host_graphics]
pyz = PYZ(a.pure)
icon = os.path.join(ICONS, "alpha-numerical-studio.ico" if sys.platform == "win32" else "alpha-numerical-studio.icns")
icon = icon if os.path.exists(icon) else None
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="AlphaNumericalStudio",
          console=False, icon=icon, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="AlphaNumericalStudio", upx=False)
