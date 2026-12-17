# GRIN release videos

## Publish a release

For each stable `vX.Y.Z` release, include two to four short plain-text bullets per language in the GitHub description. Use these headings.

```md
## EN
- First change
- Second change

## PT
- Primeira mudança
- Segunda mudança
```

Other sections can follow under separate level-two headings. The first four versions use translations in `grin/i18n.py`. After the Windows upload, the site job reads published releases, updates main and requests a Pages build. For a local refresh, run `python docs/releases.py` from the repository root with gh signed in. Missing translations stop the refresh before the JSON is written. Run `python docs/make_site.py` for an offline build from the cache.

## Prepare a video before publishing

1. Edit the English and Portuguese pairs in `RELEASE_VIDEO` in `grin/i18n.py`. Use `|` for line breaks and wrap green words in asterisks. Use up to three lines of 30 characters each.
2. Edit `eventos.json`. Set the tag, duration and poster time in seconds. Each scene lists start time, panel, frog pose and caption key. Choose a panel from `detect`, `choice`, `labels`, `progress` and `notice`. Poses include `calmo`, `perg`, `roda` and `ok`. Leave 6–7 seconds per scene. Each transition takes 0.8 seconds. Sound events list time, effect from `som.py` and value (zero for named effects). New panel designs go in `scene.js`.
3. On Windows with Chrome, Cascadia Mono and ffmpeg on PATH, run `python -m pip install playwright numpy scipy` and `python docs/release-video/render.py`. This writes both MP4 and JPG pairs under `docs/media` for the selected tag.
4. Review the entire videos and step through transitions. Check for missing text, clipping, flashes and changes of pose closer than 0.8 seconds. Commit the pairs with the script changes. The site picks up matching files when the tag appears in the release feed.
5. Attach both MP4s with `gh release upload vX.Y.Z docs/media/grin-vX.Y.Z-en.mp4 docs/media/grin-vX.Y.Z-pt.mp4`, replacing the tag in all three places.
