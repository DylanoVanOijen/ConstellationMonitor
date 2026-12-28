"""The DNS helper program (WP6b.3; implementation design 6.11.9.10, WB-15
Option B2). Never imported by the application: ``dns_resolver`` starts it
by its absolute path as a fresh, isolated interpreter, one process per
lookup. Standard library only; it loads no application code.

Arguments: host, port, absolute deadline on the system-wide monotonic
clock. Answer on stdout, one JSON object, then the end of the stream:

    {"addresses": [[family, type, proto, [address, port, ...]], ...]}
    {"error": <getaddrinfo error number, or null>}

The operating system ends the process at the deadline (``SIGALRM`` with
its default action), also while ``getaddrinfo`` blocks and also when the
parent process is gone.
"""

import signal
import sys
import time


def limit_lifetime(deadline_at: float) -> bool:
    """Arm the alarm; False when the deadline has already passed."""
    # An ignored or blocked signal is inherited from the parent.
    for number in (signal.SIGALRM, signal.SIGTERM):
        signal.signal(number, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGTERM})
    remaining = deadline_at - time.monotonic()
    if remaining <= 0:
        return False
    # At least 1 microsecond: 0 would switch the alarm off.
    signal.setitimer(signal.ITIMER_REAL, max(remaining, 1e-6))
    return True


def lookup(host: str, port: int) -> dict:
    import socket

    try:
        found = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    except socket.gaierror as exc:
        return {"error": exc.errno}
    except (OSError, ValueError):
        return {"error": None}
    return {"addresses": [[int(family), int(kind), proto, list(address)]
                          for family, kind, proto, _, address in found]}


def main(arguments: list[str]) -> int:
    host, port, deadline_at = arguments
    if not limit_lifetime(float(deadline_at)):
        return 1
    import json

    sys.stdout.write(json.dumps(lookup(host, int(port))))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
