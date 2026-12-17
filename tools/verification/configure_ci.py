"""Isolate CI caches, recovery and solver discovery on each hosted runner."""
import os
from pathlib import Path

scratch = Path(os.environ["RUNNER_TEMP"]).resolve()
with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as env:
    for key, name in {
        "XDG_CACHE_HOME": "alpha-cache",
        "XDG_CONFIG_HOME": "alpha-config",
        "XDG_STATE_HOME": "alpha-state",
        "ALPHA_NUMERICAL_DATA": "alpha-data",
        "ALPHA_NUMERICAL_RECOVERY_DIR": "alpha-recovery",
    }.items():
        print(f"{key}={scratch / name}", file=env)
