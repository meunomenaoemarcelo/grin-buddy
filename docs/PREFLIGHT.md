# Check a render before delivery

Install FFmpeg on PATH. Choose a local MP4, M4V (MP4 container), MOV, MKV or WebM export. Run the check on the original export at normal speed.

```sh
grin preflight "cut 04.mp4"
grin preflight "cut 04.mp4" --json
```

Each result identifies a passage worth watching. Start and duration are in seconds in JSON. The first video track and the first audio track, when present, are checked in one local pass.

| Warning | Trigger |
| --- | --- |
| black | At least 0.25 seconds of near-black frames |
| silence | At least 1 second below -50 dB across the audio channels |
| freeze | At least 1 second with very little picture change (FFmpeg noise tolerance -60 dB) |

Fades, title cards, intentional pauses and still images can trigger warnings. Shorter glitches may pass unnoticed. No audio track means no silence check. A freeze continuing to the end uses the output duration as an estimate, which can include trailing audio. Review flagged passages by eye and ear. A clean report cannot certify a delivery.

The scan reads the file without changing it. It stops with an error after 30 minutes of processing or more than 10,000 warnings. Use a shorter export if necessary. External links, network paths and playlists are unsupported.
