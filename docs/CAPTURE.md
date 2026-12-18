# Browser screen capture

Open the review in your browser from GRIN before starting. The embedded Windows player disables downloads, so screen recording is available only in the browser. In the browser, choose **Record screen**, review the privacy notice, optionally enable system audio and the camera, then select a window or screen in the browser picker.

A recording includes everything visible on the selected surface. Hide notifications and private material first. The microphone used by the review is separate. Camera capture is optional and is composited in the corner. System audio depends on the platform and the selected source.

Choose **Stop and save**, then click **Save WebM** and check the download before leaving. The browser holds the recording in memory, which limits practical duration. Record short sessions. Closing, reloading or crashing can lose an unsaved recording. The beforeunload warning is best effort. This file stays separate from the saved review and its notes.

The local capture.js module calls getDisplayMedia after a click and uses MediaRecorder. Browsers without WebM recording support may save their default format. GRIN never uploads the recording. Camera, screen and audio behavior were exercised with synthetic streams, without real devices.
