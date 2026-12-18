# Built-in review player

On Windows, GRIN can show the review page in its own window instead of a browser tab. It is the same page with the same local server, recording and microphone. Only the frame around it changes.

> **Experimental.** The local Windows build loaded a synthetic loopback page in WebView2. The page reported H.264 and WebM support. This check did not request access to the microphone, camera or screen. Choose **Open in browser** for [screen capture](CAPTURE.md) because the embedded player disables downloads.

## When the window opens

GRIN uses its own window when all of these are true:

- the system is Windows;
- `pywebview` is installed, or included in `grin.exe`;
- the Microsoft Edge WebView2 runtime is installed (Windows 11 ships with it);
- `GRIN_PLAYER` is not set to `browser`.

Otherwise GRIN opens the page in your default browser. If WebView2 cannot start or a blank window never reaches the local review origin within 20 seconds, the player child exits with code 3 and GRIN attempts browser playback. If the player crashes after loading, reopen the review manually.

To always use the browser:

```powershell
$env:GRIN_PLAYER = "browser"
```

## How it works

`grin/player.py` runs the window in a child process. A WebView2 problem cannot freeze or close the frog.

| Who | Command |
| --- | --- |
| From source | `python -m grin.player http://127.0.0.1:PORT/#KEY` |
| `grin.exe` | `grin.exe --internal-player http://127.0.0.1:PORT/#KEY` |

The child closes itself when GRIN quits. If you open the same review again, its window comes to the front. If you open another video, the previous window closes.

## Safety

- Only `http://127.0.0.1:PORT/#KEY` is accepted. The key is the one `review.serve` creates. `localhost`, other hosts, HTTPS, `file:`, user names, paths and query strings are refused before anything starts.
- The window gets no Python API: no `js_api` and nothing exposed. pywebview's own internal messages stay, but they carry none of GRIN's functions.
- Devtools, remote debugging, downloads and `file:` URLs are off. pywebview runs in private mode, so the window keeps no cookies or storage between sessions.
- If the window ever loads a page from another address, it closes.
- The server's existing protections stay: the key, the Host and Origin checks, and the CSP.
- The microphone permission is left to WebView2's own prompt. GRIN grants nothing automatically. Without a microphone the page still lets you type notes.

## Connecting it (for the window code)

```python
from grin import player, review

server = review.serve(path, open_browser=False)    # the player opens the page, not serve
result = player.open_review(self.root, server.url)  # "player", "browser" or "" (address refused)
```

Call `open_review` from the Tk main thread. It never blocks and never raises. Use `t("player_browser")` to tell the person when the result is `"browser"`. `player.close()` closes the window.

## Dependencies

Source users can install the `webview2` extra on Windows. The [portable build guide](UX.md) explains how the optional pywebview lock, [Microsoft runtime](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution), and browser fallback fit together. Only the frozen executable accepts the internal player switch.
