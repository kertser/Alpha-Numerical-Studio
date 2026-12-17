"""Frozen-application entry point (PyInstaller)."""
import os
import sys

from elmerstudio.app import main

if __name__ == "__main__":
    # Distribution packages use existing solvers only. Source installations
    # retain their existing solver acquisition interface.
    os.environ["ALPHA_NUMERICAL_APP_ONLY"] = "1"
    sys.exit(main())
