"""Open a Tk root for a test, or skip the test when this machine's Tk is broken or missing."""
import unittest


def new_tk(test):
    try:
        import tkinter
        return tkinter.Tk()
    except Exception as e:   # TclError, ImportError, or a Tk build mismatch on CI images
        raise unittest.SkipTest(f"Tk unavailable: {e}") from None
