import sys

from grin.cli import main


def launch():
    if getattr(sys, "frozen", False) and sys.argv[1:2] == ["--internal-player"]:
        from grin import player
        if len(sys.argv) != 3:
            return player.BAD_URL
        return player.main(sys.argv[2:])
    return main()


if __name__ == "__main__":
    raise SystemExit(launch())
