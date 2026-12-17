"""The frog. Every face stays at least 0.8 s on screen: nothing in GRIN blinks or flashes."""
BODY = (" /|     |\\ ", "(_/'---'\\_)")
FACES = {
    "sleep": ("  (-)_(-) zZ", " (   o   ) "),
    "awake": ("  (o)_(o)  ", " (  \\_/  ) "),
    "work": ("  (o)_(o)  ", " (  ._.  ) "),
    "happy": ("  (^)_(^)  ", " ( \\___/ ) "),
    "ask": ("  (o)_(o) ?", " (  \\_/  ) "),
    "sad": ("  (o)_(o)  ", " ( /---\\ ) "),
}
# (face, seconds, body)
ACTS = [
    [(("  (o)_(o)  ", " (  \\_/  ) "), 0.9), ((" (o)_(o)   ", " ( \\_/   ) "), 1.6), (("   (o)_(o) ", " (   \\_/ ) "), 1.6)],
    [(("  (o)_(o) *", " (  \\_/  ) "), 1.2), (("  (O)_(O) *", " (  ._.  ) "), 0.8), (("  (O)_(O)  ", " (  =~~~~*"), 0.8),
     (("  (^)_(^)  ", " (  \\o/  ) "), 1.6)],
    [(("  (-)_(-)  ", " (   O   ) "), 1.6), (("  (-)_(-)  ", " (  ._.  ) "), 0.9)],
    [(("  (^)_(^)  ", " (  \\_/  ) "), 0.8, (" \\|     |/ ", "(_/'---'\\_)")),
     (("  (^)_(^)  ", " (  \\_/  ) "), 0.8, (" /|     |\\ ", " /'---'\\_) ")),
     (("  (^)_(^)  ", " (  \\_/  ) "), 0.8, (" \\|     |/ ", "(_/'---'\\ ")),
     (("  (^)_(^) ♪", " (  \\_/  ) "), 0.8)],
]
EVERY = 14     # seconds between acts


def lines(face):
    return (*FACES[face], *BODY)


def idle(clock):
    """The frame of the idle show at this second, or the sleeping frog."""
    turn, inside = divmod(clock, EVERY)
    inside -= 6
    if inside >= 0:
        for frame in ACTS[int(turn) % len(ACTS)]:
            if inside < frame[1]:
                return (*frame[0], *(frame[2] if len(frame) > 2 else BODY))
            inside -= frame[1]
    return lines("sleep")
