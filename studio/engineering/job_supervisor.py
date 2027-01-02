"""A private subreaper for one Linux job and its native solver descendants."""
from __future__ import annotations

import ctypes
import os
import signal
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import psutil

from . import jobs
from .contracts import decode, encode, require
from .storage import ACTIVE, event, location, transaction


def subreaper():
    # Adopt an escaped shell or MPI grandchild if its parent exits. Keep the
    # attempt and deployment leases until every adopted process is reaped.
    prctl = ctypes.CDLL(None, use_errno=True).prctl
    if prctl(36, 1, 0, 0, 0):  # PR_SET_CHILD_SUBREAPER
        errno = ctypes.get_errno()
        raise OSError(errno, os.strerror(errno))
    with_pidfd = os.pidfd_open(os.getpid())
    try:
        signal.pidfd_send_signal(with_pidfd, 0)
    finally:
        os.close(with_pidfd)


def signal_children(sig, *, skip=None):
    """Only signal descendants of the current subreaper, using stable handles."""
    supervisor = psutil.Process()
    signalled = False
    for child in supervisor.children(recursive=True):
        if child.pid == skip:
            continue
        try:
            fd = os.pidfd_open(child.pid)
            try:
                # The PID may have gone away between enumeration and pidfd_open.
                # Validate the original process and current ancestry with the fd open.
                if child.is_running() and any(p == supervisor for p in child.parents()):
                    signal.pidfd_send_signal(fd, sig)
                    signalled = True
            finally:
                os.close(fd)
        except (ProcessLookupError, psutil.NoSuchProcess):
            continue
    return signalled


def children_drained(worker):
    if worker.poll() is None:
        return False
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return True
        if pid == 0:
            return False


def supervise(root, run, fds, command):
    try:
        subreaper()
    except (OSError, AttributeError):
        with transaction(root) as db:
            jobs.status(db, run, "launch-failed", cause="Linux process supervision unavailable")
        return
    with transaction(root) as db:
        row = jobs.get(db, run)
        intent = decode(row["intent"])
        lease = root / row["attempt"] / "live"
        require(location(lease) == intent["lease"] and
                os.path.samestat(os.fstat(fds[0]), lease.stat()) and row["status"] in ACTIVE, "fenced")
        if jobs.stop_requested(db, run):
            jobs.status(db, run, "cancelled")
            return
        identity = encode(jobs.process_identity(os.getpid()))
        db.execute("INSERT INTO job_supervision(run,identity) VALUES(?,?)", (run, identity))
        event(db, "starting", run=run)

    try:
        worker = subprocess.Popen(command, pass_fds=fds, start_new_session=True, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        with transaction(root) as db:
            jobs.status(db, run, "launch-failed", cause="Could not start the solver worker")
        return

    forced = False
    sent_term = False
    while True:
        drained = children_drained(worker)
        try:
            with transaction(root, timeout=.25) as db:
                record = jobs.supervision(db, run)
                row = jobs.get(db, run)
                require(record["identity"] == identity and row["attempt"] == intent["attempt"], "fenced")
                if drained:
                    outcome = decode(record["outcome"]) if record["outcome"] else None
                    if forced:
                        db.execute("UPDATE jobs SET result=NULL,seal=NULL,artifact=NULL WHERE run=?", (run,))
                        jobs.status(db, run, "terminated", remaining=0)
                    elif outcome:
                        jobs.status(db, run, outcome["state"], **outcome["data"])
                    else:
                        # Only the worker can acknowledge a cooperative stop.
                        # A missing outcome is an interruption even when a
                        # stop request arrived after the worker died.
                        jobs.status(db, run, "interrupted", returncode=worker.returncode)
                    db.execute("UPDATE job_supervision SET problem=NULL WHERE run=?", (run,))
                    return
                if record["force_at"] is not None:
                    problem = None
                    try:
                        forced = signal_children(signal.SIGKILL) or forced
                    except (PermissionError, psutil.AccessDenied):
                        problem = "The operating system refused to signal an owned process."
                    if time.time() - record["force_at"] > 10:
                        problem = problem or "An owned process is still present. Check the workstation."
                    if problem and problem != record["problem"]:
                        db.execute("UPDATE job_supervision SET problem=? WHERE run=?", (problem, run))
                        event(db, "termination-failed", run=run, cause=problem)
                elif record["stop_at"] is not None and not sent_term and time.time() - record["stop_at"] >= 1:
                    # Give the worker's cooperative stop a chance to run. A
                    # blocked native child may still need an independent TERM.
                    try:
                        signal_children(signal.SIGTERM, skip=worker.pid if worker.returncode is None else None)
                    except (PermissionError, psutil.AccessDenied):
                        pass
                    sent_term = True
        except sqlite3.OperationalError as exc:
            if getattr(exc, "sqlite_errorcode", 0) & 255 not in (5, 6):
                raise
        time.sleep(.25)


if __name__ == "__main__":
    root, run = Path(sys.argv[1]), sys.argv[2]
    fds = tuple(map(int, sys.argv[3:]))
    try:
        supervise(root, run, fds, [sys.executable, "-m", "studio.engineering.worker", *sys.argv[1:]])
    finally:
        for fd in fds:
            os.close(fd)
    from . import sweeps
    sweeps.advance(root)
