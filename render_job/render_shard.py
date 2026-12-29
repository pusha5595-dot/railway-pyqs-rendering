"""Render a shard [start_frame, end_frame) of the 3D explainer in Blender 4+ EEVEE.

Preserves exact shot timing, geometry, AgX color management, bloom, and SSR reflections.
Outputs numbered RGB PNGs into <out_dir>/XXXXXX.png matching sync.py finish expectations.
"""
import json
import math
import runpy
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1 :]
job_dir = Path(args[0]).resolve()
out_dir = Path(args[1]).resolve()
shard = int(args[2])
total_shards = int(args[3])

out_dir.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(job_dir))
import stage  # noqa: E402

t = json.loads((job_dir / "timeline.json").read_text(encoding="utf-8"))
total_frames = int(t["count"])
chunk = math.ceil(total_frames / total_shards)
f_lo = shard * chunk
f_hi = min(total_frames, (shard + 1) * chunk)
if f_lo >= total_frames:
    print(f"Shard {shard}: empty range, exiting.")
    sys.exit(0)

print(f"Shard {shard}/{total_shards}: rendering frames [{f_lo}, {f_hi}) of {total_frames}", flush=True)

for data in t["shots"]:
    s_lo = max(data["lo"], f_lo)
    s_hi = min(data["hi"], f_hi)
    if s_lo >= s_hi:
        continue

    s = SimpleNamespace(**data, style=t["style"], fps=t["fps"])
    stage.shot = s
    b = stage.setup(t, s, False)
    b.render.engine = "BLENDER_EEVEE"
    b.render.resolution_x = int(t["width"])
    b.render.resolution_y = int(t["height"])
    b.render.resolution_percentage = 100
    b.render.image_settings.file_format = "PNG"
    b.render.image_settings.color_mode = "RGB"
    b.eevee.taa_render_samples = 2
    b.eevee.use_bloom = True
    b.eevee.bloom_intensity = 0.08
    b.eevee.bloom_threshold = 1.15
    b.eevee.bloom_radius = 5.5
    b.eevee.use_ssr = True
    b.eevee.use_ssr_refraction = False
    b.eevee.use_ssr_halfres = True
    b.eevee.use_gtao = False
    b.eevee.use_soft_shadows = True
    b.eevee.shadow_cube_size = "512"
    b.eevee.shadow_cascade_size = "512"
    b.eevee.use_overscan = False

    api = {k: getattr(stage, k) for k in "mat surface focus_on solid box cyl oval aim area pose".split()}
    api.update(bpy=bpy, cam=b.camera, scene=b, math=math, Vector=Vector, root=job_dir)
    runpy.run_path(str(job_dir / "art.py"), init_globals=api)["build"](s)

    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        if any(k in m.name for k in ("Mem", "Env", "Bac", "Cell", "Shell", "Wave")):
            m.blend_method = "BLEND"
            m.shadow_method = "NONE"

    t_shot = time.time()
    for fr in range(s_lo, s_hi):
        b.frame_set(fr)
        b.render.filepath = str(out_dir / f"{fr:06d}.png")
        bpy.ops.render.render(write_still=True)
    dt = time.time() - t_shot
    print(f"Shot {s.index} [{s_lo}, {s_hi}): {s_hi - s_lo} frames in {dt:.1f}s ({dt/(s_hi-s_lo):.2f}s/f)", flush=True)

print(f"Shard {shard} DONE.", flush=True)
