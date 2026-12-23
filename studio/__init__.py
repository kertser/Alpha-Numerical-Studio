"""Alpha-Numerical Studio - engineering simulation and analysis."""

PACKAGE_VERSION = "0.1.0.dev0"
# Keep the established display spelling for the first development build.
__version__ = (
    PACKAGE_VERSION.removesuffix(".dev0") + "-dev" if PACKAGE_VERSION.endswith(".dev0") else PACKAGE_VERSION
)
APP_NAME = "Alpha-Numerical Studio"
APP_ID = "AlphaNumericalStudio"
APP_SLUG = "alpha-numerical-studio"
FILE_EXT = ".esm"
DOCS_URL = "https://github.com/kertser/Alpha-Numerical-Studio/tree/main/docs"
