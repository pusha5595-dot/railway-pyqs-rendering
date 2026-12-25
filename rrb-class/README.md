# RRB animated classroom

Use the private branch `lecture/life-processes-hi`. Only a push changing `rrb-class/run.json` triggers this workflow. It runs separately from the older `life-processes/request.json` workflow. For another render, set mode to "video" and increase take. Mode "voice" warms the cache without rendering. Re-running an old Actions run uses the old commit.

The included lesson covers circulation, REDBOOK Biology pages 359 and 356. The dates and shifts come from that PDF. The layout and Hindi script have 10 paired cues. For another topic, update the figures, sources, question options and timing in render.py along with script.txt. A script-only change keeps the old visuals.

- Configure Actions secrets GEMINI_API_KEY_1 through GEMINI_API_KEY_10. Keep keys out of git. The trainer artwork is aman.b64, an encoded WebP.
- Each unique speech request has a deterministic lane among distinct configured keys. Up to three lanes run at once. HTTP 429 and authorization errors stop that lane. Transient server or network errors retry the same key, with two delays. Failed jobs retain completed voice clips when the cache service is available.
- Cache identity includes prompt, style, model and voice. Changed speech or cache eviction can generate new API calls. Rebuilds still use runner minutes. Respect project and account quotas.
- Outputs are under Actions → RRB animated classroom → Artifacts, retained seven days. The MP4 is 1080p with 24 fps playback, diagrams drawn at 12 fps. timing.json lists cue lengths. Listen to the generated narration before publication.
- Run python3 test_voice.py from this folder for offline tests. No live keys are required.
