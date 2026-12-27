# Monitor loss and execution environment

The historical [failure](../evidence/owner/heat-failure.txt) records errno 1 from Open MPI
and PMIx interface enumeration, a failed listener and a singleton ORTE startup failure.
The independent [browser log](../evidence/owner/owner-browser.txt) failed at socket creation
too. These failures preceded equation assembly or browser input. No old seccomp or
kernel trace survives to attribute them to a particular rule.

On this host, a program built with mpicc called MPI_Init, MPI_Comm_size and MPI_Finalize
as a singleton and under mpirun -n 2. See [probe](mpi.c) and [output](mpi.log). Sizes were 1 and 2. Project loopback and SSH
listeners, key-only authentication with strict host verification, Gmsh and serial Elmer
all worked. Chromium ran with its sandbox enabled. The solver binary and source
fingerprints are in the attempt JSON. No transport override, altered tolerance or
supervisor modification was needed.

## Reproduce

Use the [walkthrough environment](../README.md#repeatable-checks) from the repository
root. Use fresh directories. These tests start and interrupt real local attempts.

```bash
out=$(mktemp -d)
mpicc experiments/p3b2/recovery/mpi.c -o "$out/mpi"
"$out/mpi"
mpirun -n 2 "$out/mpi"
python -m pytest -q experiments/p2/test_jobs.py -k monitor
python -m pytest -q experiments/p3b2/test_monitor_lease.py
python experiments/p3b2/recovery/lease_trace.py "$out/now"
python experiments/p3b2/recovery/lease_trace.py "$out/child" children
```

The probe injects monitor loss through the existing worker fault seam. One trial
uses the first poll with a living solver. The second waits to see a subprocess.
The [first trace](immediate.jsonl) and [second trace](children.jsonl) record monotonic
elapsed time, PID, process birth time, attempt file inode, observed open files and
ordered database events. Both observed Python, ElmerSolver and orted holding the live
descriptor at injection. Both observed unknown after the worker returned. Neither
saw a surviving observed holder by then. The next service read reconciled the same
lease to interrupted. No result, user stop request or second attempt occurred.

Open file observations are samples of the observed process family. The decisive
test remains the service's exclusive lock on the original, identity-checked file.
A missed heartbeat, failed monitor, missing file or departed parent cannot establish
that the attempt has ended. The [controlled holder test](../test_monitor_lease.py)
keeps a separate process alive across the first read. It requires unknown while held,
then interrupted after release. It exercises both RuntimeError and SystemExit.
This demonstrates a sufficient cause for retention. It does not identify the
holder in the old failed trial, which has no process trace. The later socket-denied
attempts could also terminate before fault injection. Never repeat an uncertain
solve under a fresh key or delete its locks.
