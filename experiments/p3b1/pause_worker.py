"""Linux-only latency probe for measure-cad.mjs and its own disposable worker."""
import os
import signal
import sys
import time

import psutil


def pause(host_pid):
    host = psutil.Process(host_pid)
    if host.ppid() != os.getppid() or host.cmdline()[1:3] != ["-m", "web.host"]:
        raise RuntimeError("Expected the probe's private Studio host")
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        for child in host.children():
            if child.cmdline()[1:3] != ["-m", "studio.engineering.cad_worker"]:
                continue
            fd = os.pidfd_open(child.pid)
            try:
                if not child.is_running() or child.ppid() != host.pid:
                    continue
                signal.pidfd_send_signal(fd, signal.SIGSTOP)
                try:
                    time.sleep(7)
                finally:
                    signal.pidfd_send_signal(fd, signal.SIGCONT)
                return
            finally:
                os.close(fd)
        time.sleep(0.025)
    raise RuntimeError("No disposable CAD worker detected")


if __name__ == "__main__":
    pause(int(sys.argv[1]))
