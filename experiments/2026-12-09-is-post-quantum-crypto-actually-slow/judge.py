"""When is the post-quantum cost big enough to matter to a real person?"""


def matters(extra_microseconds: float, extra_bytes: int) -> bool:
    """True if switching a connection to post-quantum costs enough that someone would notice.

    You get two numbers, both compared with today's classical setup (X25519 + ECDSA certificates):
      extra_microseconds: extra CPU time for one handshake (both sides added up).
      extra_bytes:        extra crypto bytes sent during that handshake.

    Things to weigh:
      - CPU time: a person can't feel a few microseconds, but a busy server doing thousands of
        handshakes a second pays it every time. Which of those two are you judging for?
      - Bytes: a few hundred extra bytes are free; going over the first-flight budget
        (handshake.BUDGET, 14,600 bytes) costs a whole extra network round trip, which on a phone
        can be tens of milliseconds. You could count bytes, or count round trips via
        handshake.extra_round_trips().
      - Does one of them win outright, or do either count?

    Pick thresholds you could defend in the write-up, and decide them before the real run.
    """
    raise NotImplementedError("TODO(you): judge.matters — when is the post-quantum cost big enough to matter?")
