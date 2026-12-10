"""When is the post-quantum cost big enough to matter to a real person?"""

CPU_LIMIT_US = 1000.0   # 1 ms of extra CPU per handshake
BYTES_LIMIT = 1000      # 1 KB of extra crypto bytes per handshake (1 KB = 1,000 bytes here)


def matters(extra_microseconds: float, extra_bytes: int) -> bool:
    """True if switching a connection to post-quantum costs enough that someone would notice.

    Both numbers are compared with today's classical setup (X25519 + ECDSA certificates):
      extra_microseconds: extra CPU time for one handshake (both sides added up).
      extra_bytes:        extra crypto bytes sent during that handshake.

    My rule: it matters if either one goes over its line. Over 1 ms of extra CPU, or over
    1 KB of extra bytes. Either one alone is enough; being faster or smaller never matters.
    """
    return bool(extra_microseconds > CPU_LIMIT_US or extra_bytes > BYTES_LIMIT)
