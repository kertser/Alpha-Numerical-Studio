"""Process-owned work leases keep update activation separate from running studies."""
from __future__ import annotations

import os
import uuid
from contextlib import contextmanager
from functools import wraps
from pathlib import Path

from .solver_storage import FileLock, SolverError
from .solvers import data_dir


def default_update_root():
    return Path(os.environ.get("ALPHA_NUMERICAL_UPDATE_ACTIVITY") or os.environ.get("ALPHA_NUMERICAL_UPDATES") or Path(data_dir()) / "updates").expanduser().absolute()


@contextmanager
def simulation_lease(root=None, *, share=False):
    root = Path(root) if root is not None else default_update_root()
    activity = root / "activity"
    activity.mkdir(parents=True, exist_ok=True)
    lease = activity / (uuid.uuid4().hex + ".lease")
    lock = FileLock(lease)
    with FileLock(activity / ".gate"):
        lock.__enter__()
    try:
        # An isolated POSIX worker may inherit the locked open file description.
        yield lock.file.fileno() if share else None
    finally:
        with FileLock(activity / ".gate"):
            lock.__exit__(None, None, None)
            if share:
                # Leave the directory entry visible while a child still holds the lock.
                # idle_for_activation reaps a stale lease after the last process exits.
                try:
                    with FileLock(lease, wait=0):
                        lease.unlink(missing_ok=True)
                except SolverError:
                    pass
            else:
                lease.unlink(missing_ok=True)


@contextmanager
def idle_for_activation(root):
    activity = Path(root) / "activity"
    activity.mkdir(parents=True, exist_ok=True)
    with FileLock(activity / ".gate", wait=10):
        for lease in activity.glob("*.lease"):
            try:
                with FileLock(lease, wait=0):
                    pass
            except SolverError as exc:
                raise SolverError("A simulation is active. Wait for it to finish before changing the deployment.") from exc
            lease.unlink(missing_ok=True)
        yield


def protect_simulation(fn):
    @wraps(fn)
    def guarded(*args, **kwargs):
        with simulation_lease():
            return fn(*args, **kwargs)
    return guarded
