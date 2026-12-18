# The GRIN tour

`grin/onboarding.py` is a short tour for people who open GRIN for the first time. It has five pages:

1. **Welcome.** The frog in the corner shows exports, review notes and questions from your AI.
2. **Project.** `/load`, `/stopped`, `/next` and `/decided` keep where you stopped, what comes next and what you decided.
3. **Review.** A pretend 24-second clip plays. Three sample notes appear at 0:04, 0:11 and 0:19, each with a marker on the bar. They stay on screen after the clip ends. Play again starts the clip over.
4. **Your AI.** A sample progress bar and a sample question show what an agent sends with `grin mark` and `grin ask`.
5. **Tips.** Type `/` to see every command. The review keys are Space, the arrows and N. The tips also cover `/eject`, `/apps` and `/language`, and say that nothing leaves the computer.

## It saves nothing

The tour reads no project, review, progress or question. It does not write config, progress, notes or files. The sample notes, the clip and the progress bar live only in the module. Only `t()` reads the config, to pick the language.

## No blinking

The pretend review moves one second every `STEP_MS` (1000 ms). Nothing in the tour changes faster than 0.8 s. Notes and markers appear once and stay. No color toggles back and forth.

## Opening it

The module only defines the words. The caller registers them and opens the tour:

```python
from grin import i18n, onboarding

i18n.WORDS.update(onboarding.STRINGS)   # once, at startup
tour = onboarding.show(root)            # a Toplevel above the GRIN window
```

`show(parent)` returns a `Tour`. Its window is `tour.top`. `tour.close()` closes it and cancels the timer. Closing it from the window manager also cancels the timer.

Keys: Right goes to the next page, Left goes back, Esc closes. On the review page, Space plays or pauses.

## Words

Every sentence is in `STRINGS`, in English and Portuguese, as `key: (en, pt)`. Every key starts with `tour_`, so registering the words cannot replace one already in `i18n.WORDS`. Add a sentence to both languages, with the same `{}` placeholders.

Importing `grin.onboarding` loads neither tkinter nor `grin.ui`. Both are loaded inside `show()`.

## Tests

`python -m unittest discover tests` runs `tests/test_onboarding.py`. The checks are:

- Every sentence has both languages and matching placeholders.
- No key replaces another word.
- `STEP_MS` is at least 800.
- The pretend notes are in order and inside the clip.
- Importing the module needs no screen.

When a screen is available, the tests also go through every page in both languages. They play the pretend review tick by tick, and they check that leaving or closing cancels the timer. A temporary GRIN folder must stay unchanged throughout.
