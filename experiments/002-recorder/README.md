# Experiment 002: recorder

The first recorder. It follows [docs/ko/02-recorder.md](../../docs/ko/02-recorder.md): register the task, record the whole screen, leave markers in an always-on-top window, attach input and output files, then run the analysis from experiment 001.

```bash
python server.py     # then open http://127.0.0.1:8765 in Chrome or Edge
```

Needs Python 3.11+ and `ffmpeg` on PATH. The analysis button also needs what experiment 001 needs, and the model settings in the repo's `.env`.

- Listens on 127.0.0.1 only. Recordings are saved in `recordings/<id>/` (git-ignored) in the layout `analyze.py` reads.
- The marker window uses the Document Picture-in-Picture API (Chrome/Edge 116+). Without it, markers are left in the recorder tab.
- A marker's time is the moment its type button is pressed, not when Enter is hit.
- Only "분석" sends anything out: key scene images and file comparison results go to the model in `.env`.
- The browser records webm with no reliable frame rate; the server re-encodes it to a constant 10 fps mp4, at most 1920 wide.

Not yet: reviewing and editing the step list, answering questions in the page, reusing a registered task, pausing.
