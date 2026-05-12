# Kangana Avatar Demo

A self-serve avatar demo for the gaming team. Upload a `.glb` file, and the demo
page lip-syncs Kangana through four scripted lines of dialogue.

## Live

- **Upload page** — drag-and-drop a new `.glb`: `/upload.html`
- **Demo page** — click any line to hear her speak: `/kangana-only.html`

Both pages share the same host. Whichever GLB was uploaded most recently is
the one the demo plays.

## How it works

```
gaming team  ──▶  upload.html  ──▶  POST /upload
                                       │
                                       ▼
                              avatars/kangana_<ts>.glb
                              avatars/current.txt  ◀── pointer
                                       ▲
                                       │
                              GET /avatars/kangana.glb
                                       │
                                       ▼
demo viewer  ◀──  kangana-only.html  (TalkingHead + three.js)
```

- Uploads land in a **new timestamped file** — never overwrites the live avatar
  mid-write. A one-line `current.txt` pointer flips atomically at the end.
- The canonical demo URL `/avatars/kangana.glb` is served by a dynamic endpoint
  that reads the pointer and streams the named file. The demo never has to
  change its URL.
- The server keeps only the last 3 uploads on disk to bound storage.
- The uploaded bytes are byte-identical to what the demo loads — **no
  transformation, no re-compression, no remapping** anywhere in the serving
  code. The only check on upload is that the first four bytes are `glTF`
  (the GLB magic).

## Run locally

```bash
# 1. install playwright (only needed if you want to run the verification test)
pip install playwright
python -m playwright install chromium

# 2. start the server (HTTP/1.1, threaded, on port 8091)
python serve.py

# 3. open in a browser
#    http://127.0.0.1:8091/upload.html
#    http://127.0.0.1:8091/kangana-only.html
```

To expose publicly, point an ngrok tunnel at port 8091:

```bash
ngrok http 8091
```

## Layout

```
.
├── serve.py            HTTP/1.1 threaded server + /upload endpoint
├── upload.html         drag-and-drop upload UI
├── kangana-only.html   the demo (loads avatars/kangana.glb)
├── avatars/            current.txt + timestamped GLBs
├── audio-demo/         4 pre-rendered voice clips (mp3 + word timings)
└── modules/            TalkingHead library (talkinghead.mjs + deps)
```

## Voice lines

The four clickable lines correspond to `audio-demo/line0..3.mp3`. Each clip
ships with a `lineN.json` containing word-level timing produced by an
alignment pass. The demo uses TalkingHead's `speakAudio()` to drive the
visemes from those timings — the audio is not re-synthesised.

To swap voice lines, replace the mp3+json pairs in `audio-demo/` and update
the four `<div class="line">` entries in `kangana-only.html`.

## Avatar requirements

The GLB you upload should be Mixamo-rigged (humanoid skeleton with `Hips`,
`Spine`, `Spine1`, `Spine2`, `Neck`, `Head`, shoulder/arm/leg chains) and
carry ARKit-compatible blendshapes on the head mesh
(`viseme_*`, `mouthOpen`, `eyeBlinkLeft/Right`, etc.). Avaturn's free
exports satisfy this.

If your GLB doesn't render, the most common reasons are:

1. **Magic-byte mismatch** — file is corrupted or truncated. Run the source
   file through `https://gltf-viewer.donmccurdy.com/` as a sanity check.
2. **No Mixamo skeleton** — bone names don't match, retargeting fails.
3. **Missing viseme blendshapes** — lipsync runs but the mouth stays shut.

## Credits

- [TalkingHead](https://github.com/met4citizen/TalkingHead) by met4citizen
  (MIT) — the lip-sync engine.
- [three.js](https://threejs.org/) — the renderer.
