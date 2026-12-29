"""Realistic cinematic 3D Hindi explainer — DNA Copying & Variation (NCERT Class 10 Ch. 7).

Driven by stage.py (Blender 4.0+). Every shot is built in a fresh Cycles/AgX scene
with physically based shaders, beveled high-resolution geometry, and dark-field
microscopy lighting tailored to 9:16 vertical framing.
"""

import random
import bmesh
from mathutils import Euler, Matrix

# ── Palette (linear RGB for AgX) ──────────────────────────────────────────────
BG_COOL = (0.008, 0.020, 0.045)
BG_WARM = (0.055, 0.014, 0.006)
CYAN_CORE = (0.06, 0.58, 0.72)
CYAN_RIM = (0.28, 0.90, 0.98)
TEAL_DEEP = (0.025, 0.22, 0.30)
GOLD_ENERGY = (1.00, 0.62, 0.14)
ORANGE_HERO = (1.00, 0.24, 0.05)
ORANGE_CORE = (0.95, 0.32, 0.07)
SLIDE_DARK = (0.018, 0.026, 0.038)
STEEL_ENZYME = (0.42, 0.54, 0.66)
DEAD_SLATE = (0.14, 0.16, 0.20)


# ── Blender 4.0 safe shader helpers ───────────────────────────────────────────
def _set_input(node, names, value):
    for name in names:
        sock = node.inputs.get(name)
        if sock is not None:
            sock.default_value = value
            return sock
    return None


def _get_input(node, names):
    for name in names:
        sock = node.inputs.get(name)
        if sock is not None:
            return sock
    return None


def _new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    return m, nt, out


def make_membrane_mat(name, base_col=CYAN_CORE, rim_col=CYAN_RIM, rough=0.10,
                      emit_strength=2.2, core_alpha=0.12, bump_scale=28.0, bump_dist=0.012):
    """Translucent refractive lipid membrane with crisp dark-field Fresnel rim."""
    m, nt, out = _new_mat(name)
    links = nt.links

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (180, 120)
    _set_input(bsdf, ["Base Color"], (*base_col, 1.0))
    _set_input(bsdf, ["Roughness"], rough)
    _set_input(bsdf, ["IOR"], 1.38)
    _set_input(bsdf, ["Specular IOR Level", "Specular"], 0.72)
    _set_input(bsdf, ["Coat Weight", "Clearcoat"], 0.85)
    _set_input(bsdf, ["Coat Roughness", "Clearcoat Roughness"], 0.06)
    _set_input(bsdf, ["Transmission Weight", "Transmission"], 0.78)
    _set_input(bsdf, ["Alpha"], 1.0)

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-360, 260)
    lw.inputs["Blend"].default_value = 0.28

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-160, 260)
    ramp.color_ramp.elements[0].position = 0.56
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp.color_ramp.elements[1].position = 0.96
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    links.new(lw.outputs["Facing"], ramp.inputs["Fac"])

    # Noise micro-relief for authentic biological cell surface
    coord = nt.nodes.new("ShaderNodeTexCoord")
    coord.location = (-680, -140)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-440, -140)
    noise.inputs["Scale"].default_value = bump_scale
    noise.inputs["Detail"].default_value = 7.0
    noise.inputs["Roughness"].default_value = 0.62
    links.new(coord.outputs["Object"], noise.inputs["Vector"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-140, -140)
    bump.inputs["Strength"].default_value = 0.36
    bump.inputs["Distance"].default_value = bump_dist
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # Rim emission for luminous dark-field outline
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.location = (180, -140)
    emit.inputs["Color"].default_value = (*rim_col, 1.0)
    emit.inputs["Strength"].default_value = emit_strength

    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.location = (180, -300)
    transp.inputs["Color"].default_value = (0.85, 0.96, 1.0, 1.0)

    mix_core = nt.nodes.new("ShaderNodeMixShader")
    mix_core.location = (380, -40)
    mix_core.inputs["Fac"].default_value = core_alpha
    links.new(transp.outputs["BSDF"], mix_core.inputs[1])
    links.new(bsdf.outputs["BSDF"], mix_core.inputs[2])

    mix_rim = nt.nodes.new("ShaderNodeMixShader")
    mix_rim.location = (490, 80)
    links.new(ramp.outputs["Color"], mix_rim.inputs["Fac"])
    links.new(mix_core.outputs["Shader"], mix_rim.inputs[1])
    links.new(emit.outputs["Emission"], mix_rim.inputs[2])
    links.new(mix_rim.outputs["Shader"], out.inputs["Surface"])
    m.diffuse_color = (*base_col, 0.7)
    return m


def make_bio_solid_mat(name, base_col, rough=0.28, metal=0.0, sss=0.35,
                       emit_col=None, emit_strength=0.0, bump_scale=35.0,
                       bump_dist=0.008, coat=0.45):
    m = mat(name, base_col, metal=metal, rough=rough)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    _set_input(bsdf, ["Subsurface Weight", "Subsurface"], sss)
    _set_input(bsdf, ["Subsurface Scale"], 0.08)
    _set_input(bsdf, ["Coat Weight", "Clearcoat"], coat)
    _set_input(bsdf, ["Coat Roughness", "Clearcoat Roughness"], 0.14)
    _set_input(bsdf, ["Specular IOR Level", "Specular"], 0.58)
    if emit_col is not None and emit_strength > 0:
        _set_input(bsdf, ["Emission Color", "Emission"], (*emit_col, 1.0))
        _set_input(bsdf, ["Emission Strength"], emit_strength)
    surface(m, frequency=bump_scale, relief=bump_dist, variation=0.10)
    return m


def make_glow_mat(name, color, strength=4.0):
    m, nt, out = _new_mat(name)
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    m.diffuse_color = (*color, 1.0)
    return m


def make_slide_mat(name="QuartzSlide", warm=0.0):
    """Dark-field optical quartz microscope slide with fine mineral micro-scratches."""
    col = (
        SLIDE_DARK[0] * (1 - warm) + 0.065 * warm,
        SLIDE_DARK[1] * (1 - warm) + 0.025 * warm,
        SLIDE_DARK[2] * (1 - warm) + 0.015 * warm,
    )
    m = mat(name, col, metal=0.08, rough=0.22)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    _set_input(bsdf, ["Coat Weight", "Clearcoat"], 0.85)
    _set_input(bsdf, ["Coat Roughness", "Clearcoat Roughness"], 0.12)
    _set_input(bsdf, ["Specular IOR Level", "Specular"], 0.65)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 95.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.72
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    remap = nt.nodes.new("ShaderNodeMapRange")
    remap.inputs["To Min"].default_value = 0.14
    remap.inputs["To Max"].default_value = 0.36
    nt.links.new(noise.outputs["Fac"], remap.inputs["Value"])
    nt.links.new(remap.outputs["Result"], bsdf.inputs["Roughness"])
    return m


def make_metal_mat(name, base_col=STEEL_ENZYME, rough=0.24, metal=0.90):
    m = mat(name, base_col, metal=metal, rough=rough)
    surface(m, frequency=120.0, relief=0.003, variation=0.08)
    return m


# ── Animation helpers ─────────────────────────────────────────────────────────
def smooth_interp(ob, mode="BEZIER"):
    if ob.animation_data and ob.animation_data.action:
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = mode


def animate_emission(material, u_points, s):
    """Animate Principled BSDF Emission Strength or Emission node Strength."""
    nt = material.node_tree
    target_sock = None
    for n in nt.nodes:
        if n.type == "EMISSION":
            target_sock = n.inputs["Strength"]
            break
        if n.type == "BSDF_PRINCIPLED":
            target_sock = n.inputs.get("Emission Strength")
            if target_sock is not None:
                break
    if target_sock is None:
        return
    for u, val in u_points:
        frame = s.lo + round(max(0.0, min(1.0, u)) * (s.frames - 1))
        target_sock.default_value = val
        target_sock.keyframe_insert("default_value", frame=frame)


def animate_scale_keys(ob, u_vals, s):
    for u, val in u_vals:
        pose(ob, u, scale=val)


# ── High-detail procedural geometry builders ──────────────────────────────────
def make_parent_empty(name, loc=(0, 0, 0)):
    empty = bpy.data.objects.new(name, None)
    empty.location = loc
    bpy.context.collection.objects.link(empty)
    return empty


def _attach(child, parent):
    if parent is not None:
        child.parent = parent
    return child


def make_tube_curve(name, points, radius, m, parent=None, res_u=16, bevel_res=8, radii=None):
    curve_data = bpy.data.curves.new(name + "_curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = res_u
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = bevel_res
    curve_data.use_fill_caps = True
    spline = curve_data.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for idx, pt in enumerate(points):
        spline.points[idx].co = (pt[0], pt[1], pt[2], 1.0)
        if radii is not None:
            spline.points[idx].radius = radii[idx]
    # Convert to smooth NURBS for continuous silky highlights
    spline.type = "NURBS"
    spline.use_endpoint_u = True
    spline.order_u = min(4, len(points))
    ob = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(m)
    return _attach(ob, parent)


def make_slide_stage(z=-1.6, warm=0.0, reticle=True, debris_count=26, seed=7):
    """Dark-field quartz microscope slide with etched rings and angular mineral specks."""
    rng = random.Random(seed)
    m_slide = make_slide_mat("QuartzSlide", warm=warm)
    slide = cyl((0, 0, z - 0.16), 14.0, 0.32, m_slide, bevel=0.025)
    slide.name = "MicroscopeSlide"

    # Subtle etched calibration rings on slide surface
    if reticle:
        ring_col = (0.14, 0.55, 0.68) if warm < 0.5 else (0.72, 0.36, 0.12)
        m_ring = make_glow_mat("EtchedReticle", ring_col, strength=0.65)
        for r in (2.2, 4.0, 6.2):
            bpy.ops.mesh.primitive_torus_add(
                major_segments=128, minor_segments=16,
                major_radius=r, minor_radius=0.0085,
                location=(0, 0, z + 0.005)
            )
            ring = bpy.context.object
            ring.data.materials.append(m_ring)
            for p in ring.data.polygons:
                p.use_smooth = True

    # Irregular mineral micro-shards (chipped faceted profiles, never uniform spheres)
    m_mineral = make_bio_solid_mat(
        "MineralSpeck", (0.16, 0.22, 0.28) if warm < 0.5 else (0.28, 0.18, 0.12),
        rough=0.58, sss=0.0, coat=0.15, bump_scale=65.0, bump_dist=0.01
    )
    for i in range(debris_count):
        ang = rng.uniform(0, math.tau)
        dist = rng.uniform(1.6, 8.5)
        sx, sy, sz = rng.uniform(0.05, 0.16), rng.uniform(0.04, 0.13), rng.uniform(0.025, 0.075)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        for v in bm.verts:
            jitter = rng.uniform(0.68, 1.22)
            v.co.x *= sx * jitter
            v.co.y *= sy * rng.uniform(0.70, 1.20)
            v.co.z *= sz * rng.uniform(0.60, 1.15)
        mesh = bpy.data.meshes.new(f"Mineral_{i}")
        bm.to_mesh(mesh)
        bm.free()
        ob = bpy.data.objects.new(f"Mineral_{i}", mesh)
        ob.location = (math.cos(ang) * dist, math.sin(ang) * dist, z + sz * 0.42)
        ob.rotation_euler = (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, math.tau))
        ob.data.materials.append(m_mineral)
        bpy.context.collection.objects.link(ob)

    return slide


def make_organic_cell(name, loc=(0, 0, 0), rx=1.45, ry=1.45, rz=1.35, pinch=0.0,
                      open_cut=False, seed=0, m_mem=None, segs=80, rings=48):
    """High-resolution organic membrane mesh with optional equatorial pinch and cutaway."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    to_del = []
    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Organic multi-harmonic lipid surface undulation
        wobble = (
            1.0
            + 0.042 * math.sin(3.0 * nx + seed) * math.cos(2.7 * ny - seed * 0.5)
            + 0.025 * math.cos(5.2 * nz + 2.1 * nx + seed * 1.3)
        )
        # Cytokinesis pinch near equator
        pinch_factor = 1.0 - pinch * math.exp(-((nz * 2.5) ** 2))
        v.co.x = nx * rx * wobble * pinch_factor
        v.co.y = ny * ry * wobble * pinch_factor
        v.co.z = nz * rz * wobble * (1.0 + 0.35 * pinch)
        if open_cut and ny < -0.10 and nz > -0.35:
            to_del.append(v)

    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="VERTS")

    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    ob = bpy.data.objects.new(name, mesh)
    ob.location = loc
    bpy.context.collection.objects.link(ob)
    if m_mem is not None:
        ob.data.materials.append(m_mem)
    if open_cut:
        sol = ob.modifiers.new("Wall", "SOLIDIFY")
        sol.thickness = 0.075
        sol.offset = -1.0
        bev = ob.modifiers.new("LipBevel", "BEVEL")
        bev.width = 0.018
        bev.segments = 3
    return ob


def make_mitochondrion(name, loc, rot_deg, scale, m_outer, m_inner, parent=None):
    """Curved bean-shaped mitochondrion with smooth rounded ends and inner cristae glow."""
    root_ob = make_parent_empty(name, loc)
    root_ob.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    root_ob.scale = (scale, scale, scale)
    _attach(root_ob, parent)

    pts = [
        (-0.36, 0.05, 0.0),
        (-0.24, 0.00, 0.01),
        (-0.08, -0.04, 0.02),
        (0.08, -0.04, -0.02),
        (0.24, 0.00, -0.01),
        (0.36, 0.06, 0.0),
    ]
    radii = [0.22, 0.92, 1.06, 1.06, 0.92, 0.22]
    make_tube_curve(name + "_body", pts, 0.145, m_outer, parent=root_ob, res_u=16, bevel_res=12, radii=radii)
    # Recessed inner cristae coils
    make_tube_curve(name + "_core", pts[1:-1], 0.068, m_inner, parent=root_ob, res_u=12, bevel_res=8, radii=[0.55, 1.0, 1.0, 0.55])
    # Rounded end caps so ends never show flat pipe cuts
    for ex, ey in ((-0.35, 0.05), (0.35, 0.06)):
        cap = oval((ex, ey, 0.0), (0.045, 0.045, 0.045), m_outer)
        _attach(cap, root_ob)
    return root_ob


def make_dna_helix(name, origin=(0, 0, 0), height=4.4, radius=0.46, turns=1.65,
                   rungs=22, strand_r=0.055, m_strand_a=None, m_strand_b=None,
                   m_rung_a=None, m_rung_b=None, variant_idx=None, m_variant=None,
                   unzip_from=None, unzip_spread=0.65, twist_offset=0.0, parent=None):
    """High-detail sculpted DNA double helix with smooth NURBS ribbons and proportional beads."""
    root_ob = make_parent_empty(name, origin)
    _attach(root_ob, parent)

    steps = max(48, rungs * 3)
    pts_a, pts_b = [], []
    for i in range(steps + 1):
        t = i / steps
        z = (t - 0.5) * height
        ang = t * turns * math.tau + twist_offset
        spread = 0.0
        if unzip_from is not None and t > unzip_from:
            k = (t - unzip_from) / max(1e-5, 1.0 - unzip_from)
            spread = unzip_spread * (k ** 1.35)
        pts_a.append((math.cos(ang) * (radius + spread), math.sin(ang) * (radius + spread), z))
        pts_b.append((-math.cos(ang) * (radius + spread), -math.sin(ang) * (radius + spread), z))

    make_tube_curve(f"{name}_strandA", pts_a, strand_r, m_strand_a, parent=root_ob, res_u=18, bevel_res=10)
    make_tube_curve(f"{name}_strandB", pts_b, strand_r, m_strand_b, parent=root_ob, res_u=18, bevel_res=10)

    # Paired beveled base-pair rungs scaled cleanly to strand_r
    m_bond = make_metal_mat(f"{name}_bond", (0.72, 0.85, 0.94), rough=0.18, metal=0.92)
    rung_r = strand_r * 0.56
    bead_r = strand_r * 1.18
    collar_r = strand_r * 0.68
    rung_objs = []
    for j in range(rungs):
        t = (j + 0.5) / rungs
        z = (t - 0.5) * height
        ang = t * turns * math.tau + twist_offset
        spread = 0.0
        if unzip_from is not None and t > unzip_from:
            k = (t - unzip_from) / max(1e-5, 1.0 - unzip_from)
            spread = unzip_spread * (k ** 1.35)
        r_eff = radius + spread
        pa = Vector((math.cos(ang) * r_eff, math.sin(ang) * r_eff, z))
        pb = Vector((-math.cos(ang) * r_eff, -math.sin(ang) * r_eff, z))
        vec = pb - pa
        is_var = (variant_idx is not None and j == variant_idx)
        mat_l = m_variant if is_var else (m_rung_a if j % 2 == 0 else m_rung_b)
        mat_r = m_variant if is_var else (m_rung_b if j % 2 == 0 else m_rung_a)

        # Split smoothly if unzipped above fork
        if spread > 0.05:
            half_len = max(radius * 0.45, radius * 0.65)
            dir_v = vec.normalized()
            c_a = pa + dir_v * (half_len * 0.5)
            c_b = pb - dir_v * (half_len * 0.5)
            for side_c, side_m in ((c_a, mat_l), (c_b, mat_r)):
                r_ob = cyl(side_c, rung_r, half_len, side_m, bevel=rung_r * 0.22)
                r_ob.rotation_euler = dir_v.to_track_quat("Z", "Y").to_euler()
                _attach(r_ob, root_ob)
        else:
            half_len = max(radius * 0.35, vec.length * 0.46)
            dir_v = vec.normalized()
            c_a = pa + dir_v * (vec.length * 0.25)
            c_b = pb - dir_v * (vec.length * 0.25)
            r1 = cyl(c_a, rung_r * (1.22 if is_var else 1.0), half_len, mat_l, bevel=rung_r * 0.22)
            r1.rotation_euler = dir_v.to_track_quat("Z", "Y").to_euler()
            r2 = cyl(c_b, rung_r * (1.22 if is_var else 1.0), half_len, mat_r, bevel=rung_r * 0.22)
            r2.rotation_euler = dir_v.to_track_quat("Z", "Y").to_euler()
            collar = cyl((0, 0, z), collar_r * (1.35 if is_var else 1.0), strand_r * 0.95, m_variant if is_var else m_bond, bevel=rung_r * 0.22)
            collar.rotation_euler = dir_v.to_track_quat("Z", "Y").to_euler()
            _attach(r1, root_ob)
            _attach(r2, root_ob)
            _attach(collar, root_ob)
            if is_var:
                rung_objs.extend([r1, r2, collar])

        # Proportional phosphate backbone beads at anchor nodes
        for pt in (pa, pb):
            bead = oval(pt, (bead_r, bead_r, bead_r), m_strand_a if pt == pa else m_strand_b)
            _attach(bead, root_ob)

    return root_ob, rung_objs


def make_replisome_ring(name, loc=(0, 0, 0), radius=0.78, m_metal=None, m_accent=None, parent=None):
    """Multi-part enzymatic molecular ring that clamps around the replication fork."""
    root_ob = make_parent_empty(name, loc)
    _attach(root_ob, parent)
    bpy.ops.mesh.primitive_torus_add(
        major_segments=96, minor_segments=32,
        major_radius=radius, minor_radius=0.105,
        location=(0, 0, 0)
    )
    torus = bpy.context.object
    torus.data.materials.append(m_metal)
    for p in torus.data.polygons:
        p.use_smooth = True
    _attach(torus, root_ob)

    for k in range(6):
        ang = k * math.tau / 6.0
        px, py = math.cos(ang) * radius, math.sin(ang) * radius
        clamp = box((px, py, 0), (0.18, 0.24, 0.30), m_metal, bevel=0.03)
        clamp.rotation_euler = (0, 0, ang)
        _attach(clamp, root_ob)
        node = oval((px * 0.90, py * 0.90, 0), (0.075, 0.075, 0.11), m_accent)
        _attach(node, root_ob)

    return root_ob


def make_bacterium(name, loc=(0, 0, 0), rot_deg=(0, 0, 0), length=1.45, radius=0.33,
                   m_shell=None, m_core=None, pili=True, seed=0, parent=None):
    """Rod-shaped bacillus with hemispherical caps, internal nucleoid coil, and fine pili."""
    rng = random.Random(seed)
    root_ob = make_parent_empty(name, loc)
    root_ob.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    _attach(root_ob, parent)

    body_len = max(0.25, length - 2 * radius)
    # Build smooth capsule via curve-free bmesh loft
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=radius)
    for v in bm.verts:
        if v.co.z > 0:
            v.co.z += body_len * 0.5
        else:
            v.co.z -= body_len * 0.5
        # Subtle organic ridge
        w = 1.0 + 0.032 * math.sin(v.co.z * 6.5 + seed) * math.cos(math.atan2(v.co.y, v.co.x) * 3.0)
        v.co.x *= w
        v.co.y *= w
    mesh = bpy.data.meshes.new(name + "_shell")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    shell = bpy.data.objects.new(name + "_shell", mesh)
    bpy.context.collection.objects.link(shell)
    shell.data.materials.append(m_shell)
    _attach(shell, root_ob)

    # Internal luminous nucleoid DNA coil
    coil_pts = []
    for i in range(28):
        t = i / 27.0
        z = (t - 0.5) * (length * 0.62)
        ang = t * 2.4 * math.tau + seed
        cr = radius * 0.38 * (0.75 + 0.25 * math.sin(t * math.pi))
        coil_pts.append((math.cos(ang) * cr, math.sin(ang) * cr, z))
    make_tube_curve(name + "_nucleoid", coil_pts, radius * 0.145, m_core, parent=root_ob, res_u=10, bevel_res=6)

    # Fine curved pili/flagella threads
    if pili:
        for i in range(8):
            ang = rng.uniform(0, math.tau)
            z0 = rng.uniform(-length * 0.36, length * 0.36)
            sx, sy = math.cos(ang) * (radius * 0.94), math.sin(ang) * (radius * 0.94)
            dx, dy = math.cos(ang), math.sin(ang)
            plen = rng.uniform(0.28, 0.52)
            p_pts = [
                (sx, sy, z0),
                (sx + dx * plen * 0.48, sy + dy * plen * 0.48, z0 + rng.uniform(-0.12, 0.12)),
                (sx + dx * plen, sy + dy * plen, z0 + rng.uniform(-0.22, 0.22)),
            ]
            make_tube_curve(f"{name}_p{i}", p_pts, 0.011, m_shell, parent=root_ob, res_u=8, bevel_res=4)

    return root_ob


def make_chromosome(name, loc=(0, 0, 0), rot_deg=(0, 0, 0), scale=1.0,
                    m_arm=None, m_band=None, parent=None):
    """Sculpted X-shaped condensed chromosome with rounded chromatids and glowing centromere."""
    root_ob = make_parent_empty(name, loc)
    root_ob.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    root_ob.scale = (scale, scale, scale)
    _attach(root_ob, parent)

    arm_l = [
        (-0.56, 0.04, 1.32),
        (-0.46, 0.02, 1.12),
        (-0.30, -0.04, 0.62),
        (-0.10, 0.0, 0.0),
        (-0.34, 0.05, -0.78),
        (-0.52, 0.01, -1.28),
        (-0.58, -0.02, -1.48),
    ]
    radii = [0.68, 0.96, 1.0, 0.72, 1.02, 0.96, 0.68]
    arm_r = [(-x, -y, z) for (x, y, z) in arm_l]
    make_tube_curve(name + "_armL", arm_l, 0.19, m_arm, parent=root_ob, res_u=18, bevel_res=10, radii=radii)
    make_tube_curve(name + "_armR", arm_r, 0.19, m_arm, parent=root_ob, res_u=18, bevel_res=10, radii=radii)
    # Soft spherical rounded telomere caps
    for ex, ey, ez in (arm_l[0], arm_l[-1], arm_r[0], arm_r[-1]):
        cap = oval((ex, ey, ez), (0.145, 0.145, 0.145), m_arm)
        _attach(cap, root_ob)

    # Centromere cinch collar
    cinch = cyl((0, 0, 0), 0.25, 0.28, m_band, bevel=0.055)
    _attach(cinch, root_ob)
    for z in (-0.95, 0.72):
        for sx in (-1, 1):
            x = sx * (0.34 if z > 0 else 0.39)
            band = oval((x, 0.0, z), (0.215, 0.215, 0.095), m_band)
            _attach(band, root_ob)
    return root_ob


def make_bg_atmosphere_cells(count=9, seed=11, m_mem=None, m_core=None, z_range=(-0.5, 4.5), y_range=(4.0, 10.5)):
    """Soft depth-layered background cells for cinematic parallax and optical bokeh."""
    rng = random.Random(seed)
    cells = []
    for i in range(count):
        x = rng.uniform(-5.5, 5.5)
        y = rng.uniform(*y_range)
        z = rng.uniform(*z_range)
        r = rng.uniform(0.32, 0.85)
        c = oval((x, y, z), (r, r * rng.uniform(0.85, 1.15), r * rng.uniform(0.85, 1.15)), m_mem)
        core = oval((x, y, z), (r * 0.38, r * 0.38, r * 0.38), m_core)
        cells.append((c, core))
    return cells


def setup_world_and_lights(scene, key_pos=(4.2, -4.5, 5.8), key_watts=380,
                           rim_pos=(-4.8, 3.8, 4.6), rim_watts=520,
                           fill_pos=(-4.0, -3.5, 1.2), fill_watts=120,
                           target=(0, 0, 0.4), heat=0.0):
    """Dark-field microscopy studio lighting with optional amber thermal shift."""
    bg = scene.world.node_tree.nodes.get("Background")
    bg_col = tuple(BG_COOL[i] * (1 - heat) + BG_WARM[i] * heat for i in range(3))
    bg.inputs[0].default_value = (*bg_col, 1.0)
    bg.inputs[1].default_value = 0.55 + 0.35 * heat

    key_rgb = (0.76 * (1 - heat) + 1.0 * heat, 0.92 * (1 - heat) + 0.52 * heat, 1.0 * (1 - heat) + 0.22 * heat)
    rim_rgb = (1.0 * (1 - heat) + 1.0 * heat, 0.82 * (1 - heat) + 0.38 * heat, 0.55 * (1 - heat) + 0.14 * heat)
    fill_rgb = (0.28 * (1 - heat) + 0.85 * heat, 0.58 * (1 - heat) + 0.26 * heat, 0.95 * (1 - heat) + 0.12 * heat)

    k = area(key_pos, target, key_watts, 4.2, key_rgb)
    r = area(rim_pos, target, rim_watts, 3.6, rim_rgb)
    f = area(fill_pos, target, fill_watts, 5.0, fill_rgb)
    return k, r, f


# ── Shot Builders (0..9) ──────────────────────────────────────────────────────
def build(s):
    idx = s.index
    if idx == 0:
        _shot_0_living_cell(s)
    elif idx == 1:
        _shot_1_energy_pinch(s)
    elif idx == 2:
        _shot_2_nucleus_dna(s)
    elif idx == 3:
        _shot_3_dna_copying(s)
    elif idx == 4:
        _shot_4_identical_overhead(s)
    elif idx == 5:
        _shot_5_variation_macro(s)
    elif idx == 6:
        _shot_6_drastic_collapse(s)
    elif idx == 7:
        _shot_7_heatwave_survival(s)
    elif idx == 8:
        _shot_8_species_colony(s)
    elif idx == 9:
        _shot_9_two_parents_question(s)


def _shot_0_living_cell(s):
    """0.00-3.86: Healthy cell absorbing nutrients & respiring; repro ring dims on नहीं."""
    setup_world_and_lights(scene, target=(0, 0, 0.35), key_watts=400, rim_watts=620, fill_watts=110)
    make_slide_stage(z=-1.65, warm=0.0, reticle=True, debris_count=22, seed=3)

    m_mem = make_membrane_mat("CellMem0", CYAN_CORE, CYAN_RIM, emit_strength=2.2, core_alpha=0.12)
    m_nuc = make_membrane_mat("NucMem0", (0.10, 0.28, 0.72), (0.34, 0.78, 1.0), emit_strength=2.5, core_alpha=0.18)
    m_mito_o = make_bio_solid_mat("MitoOut0", (0.85, 0.36, 0.09), rough=0.28, sss=0.45, emit_col=GOLD_ENERGY, emit_strength=0.45)
    m_mito_i = make_glow_mat("MitoIn0", GOLD_ENERGY, strength=2.2)
    m_nutr = make_glow_mat("Nutrient0", (0.16, 0.96, 0.62), strength=3.0)
    m_ring = make_glow_mat("ReproRing0", ORANGE_HERO, strength=2.8)
    m_bg_m = make_membrane_mat("BgMem0", TEAL_DEEP, (0.12, 0.48, 0.62), emit_strength=0.75, core_alpha=0.08)
    m_bg_c = make_glow_mat("BgCore0", (0.08, 0.38, 0.52), strength=0.6)

    hero = make_parent_empty("HeroCell0", (0, 0, 0.25))
    cell = make_organic_cell("OuterCell0", (0, 0, 0), 1.48, 1.48, 1.38, seed=1, m_mem=m_mem)
    cell.parent = hero
    nuc = make_organic_cell("Nucleus0", (0, 0, 0.04), 0.64, 0.64, 0.60, seed=4, m_mem=m_nuc)
    nuc.parent = hero

    # Crisp sleek DNA double helix inside nucleus
    make_dna_helix("NucDNA0", (0, 0, 0.04), height=0.86, radius=0.18, turns=1.6, rungs=12,
                   strand_r=0.022, m_strand_a=make_glow_mat("SA0", CYAN_RIM, 2.6),
                   m_strand_b=make_glow_mat("SB0", GOLD_ENERGY, 2.2),
                   m_rung_a=m_mito_i, m_rung_b=m_nutr, parent=hero)

    for k, (px, py, pz, rx, ry, rz) in enumerate([
        (-0.88, -0.35, 0.42, 22, 40, -18),
        (0.84, 0.22, -0.38, -15, -35, 32),
        (-0.35, 0.68, -0.58, 35, 10, 50),
    ]):
        make_mitochondrion(f"Mito0_{k}", (px, py, pz), (rx, ry, rz), 0.78, m_mito_o, m_mito_i, parent=hero)

    # Nutrient spheres drifting inward toward the living cell
    rng = random.Random(19)
    for i in range(9):
        ang = rng.uniform(0, math.tau)
        elev = rng.uniform(-0.7, 0.75)
        start_p = (math.cos(ang) * 2.55, math.sin(ang) * 2.2 - 0.5, 0.25 + elev * 1.4)
        end_p = (math.cos(ang) * 1.05, math.sin(ang) * 0.9 - 0.1, 0.25 + elev * 0.55)
        sp = oval(start_p, (0.048, 0.048, 0.048), m_nutr)
        pose(sp, 0.0, pos=start_p)
        pose(sp, 0.85, pos=end_p)
        pose(sp, 1.0, pos=(end_p[0] * 0.72, end_p[1] * 0.72, end_p[2] * 0.8))
        smooth_interp(sp, "LINEAR")

    # Outer division ring that fits comfortably inside 9:16 crop and dims out on "रिप्रोडक्शन नहीं"
    bpy.ops.mesh.primitive_torus_add(major_segments=128, minor_segments=18, major_radius=1.82, minor_radius=0.020, location=(0, 0, 0.25))
    ring = bpy.context.object
    ring.rotation_euler = (math.radians(90), 0, 0)
    ring.data.materials.append(m_ring)
    animate_emission(m_ring, [(0.0, 2.8), (s.u - 0.06, 2.6), (s.u + 0.05, 0.12), (1.0, 0.06)], s)
    pose(ring, 0.0, scale=1.0)
    pose(ring, s.u, scale=1.06)
    pose(ring, 1.0, scale=1.14)

    # Gentle living breath on hero cell
    pose(hero, 0.0, deg=(0, 0, -10), scale=0.98)
    pose(hero, 0.45, deg=(0, 0, 6), scale=1.02)
    pose(hero, 1.0, deg=(0, 0, 22), scale=1.00)

    make_bg_atmosphere_cells(9, seed=21, m_mem=m_bg_m, m_core=m_bg_c)

    pose(cam, 0.0, pos=(0.45, -10.2, 1.35), target=(0, 0, 0.22))
    pose(cam, 1.0, pos=(-0.28, -8.3, 0.92), target=(0, 0, 0.25))
    smooth_interp(cam, "BEZIER")
    focus_on(hero, lens_mm=56, fstop=4.2)


def _shot_1_energy_pinch(s):
    """3.86-7.18: ATP energy surge lights up cell; membrane elongates & pinches."""
    setup_world_and_lights(scene, target=(0, 0, 0.3), key_watts=420, rim_watts=620, fill_watts=120, heat=0.22)
    make_slide_stage(z=-1.65, warm=0.18, reticle=True, debris_count=24, seed=8)

    m_mem = make_membrane_mat("CellMem1", CYAN_CORE, GOLD_ENERGY, emit_strength=2.2, core_alpha=0.14)
    m_nuc = make_glow_mat("NucGlow1", GOLD_ENERGY, strength=4.2)
    m_shell = make_membrane_mat("NucShell1", (0.85, 0.42, 0.10), GOLD_ENERGY, emit_strength=1.8, core_alpha=0.03)
    m_bg_m = make_membrane_mat("BgMem1", TEAL_DEEP, (0.14, 0.44, 0.62), emit_strength=0.65, core_alpha=0.08)
    m_bg_c = make_glow_mat("BgCore1", (0.12, 0.40, 0.56), strength=0.65)

    cell = make_organic_cell("ElongCell1", (0, 0, 0.35), 1.32, 1.32, 1.55, pinch=0.34, seed=5, m_mem=m_mem)
    pose(cell, 0.0, scale=(1.02, 1.02, 0.90), deg=(0, 90, -14))
    pose(cell, s.u, scale=(0.94, 0.94, 1.18), deg=(0, 90, 6))
    pose(cell, 1.0, scale=(0.86, 0.86, 1.34), deg=(0, 90, 18))

    # Expanding warm energy pulse shells around dividing core
    oval((0, 0, 0.35), (0.36, 0.36, 0.36), m_nuc)
    pulse = make_organic_cell("EnergyPulse1", (0, 0, 0.35), 0.72, 0.72, 0.72, seed=9, m_mem=m_shell)
    pose(pulse, 0.0, scale=0.65)
    pose(pulse, s.u, scale=1.55)
    pose(pulse, 1.0, scale=2.25)
    animate_emission(m_nuc, [(0.0, 2.2), (s.u, 6.2), (1.0, 3.6)], s)
    animate_emission(m_shell, [(0.0, 1.2), (s.u, 3.8), (1.0, 0.9)], s)

    # Twin daughter nuclei beginning to separate along X axis
    m_dna_dot = make_membrane_mat("DNADot1", CYAN_CORE, CYAN_RIM, emit_strength=2.2, core_alpha=0.22)
    n1 = make_organic_cell("N1", (-0.38, 0, 0.35), 0.42, 0.42, 0.42, seed=2, m_mem=m_dna_dot)
    n2 = make_organic_cell("N2", (0.38, 0, 0.35), 0.42, 0.42, 0.42, seed=3, m_mem=m_dna_dot)
    pose(n1, 0.0, pos=(-0.18, 0, 0.35))
    pose(n1, 1.0, pos=(-0.92, 0, 0.35))
    pose(n2, 0.0, pos=(0.18, 0, 0.35))
    pose(n2, 1.0, pos=(0.92, 0, 0.35))

    make_bg_atmosphere_cells(9, seed=31, m_mem=m_bg_m, m_core=m_bg_c)

    pose(cam, 0.0, pos=(-0.75, -10.8, 1.55), target=(0, 0, 0.35))
    pose(cam, 1.0, pos=(0.65, -8.8, 0.85), target=(0, 0, 0.35))
    smooth_interp(cam, "BEZIER")
    focus_on(cell, lens_mm=50, fstop=4.0)


def _shot_2_nucleus_dna(s):
    """7.18-11.08: Nuclear cutaway opens to reveal sculpted luminous DNA double helix."""
    setup_world_and_lights(scene, target=(0, 0, 0.45), key_watts=380, rim_watts=680, fill_watts=130)
    make_slide_stage(z=-2.2, warm=0.0, reticle=True, debris_count=18, seed=12)

    m_env = make_membrane_mat("NucEnv2", (0.04, 0.24, 0.56), (0.32, 0.78, 1.0), emit_strength=1.9, core_alpha=0.22, bump_scale=18.0)
    m_sa = make_bio_solid_mat("StrandA2", (0.08, 0.68, 0.88), rough=0.18, sss=0.35, emit_col=CYAN_RIM, emit_strength=1.1, coat=0.8)
    m_sb = make_bio_solid_mat("StrandB2", (0.94, 0.54, 0.14), rough=0.20, sss=0.35, emit_col=GOLD_ENERGY, emit_strength=1.2, coat=0.8)
    m_ra = make_glow_mat("RungA2", (0.28, 0.92, 0.98), strength=2.6)
    m_rb = make_glow_mat("RungB2", (1.0, 0.72, 0.24), strength=2.4)
    m_bg_m = make_membrane_mat("BgMem2", TEAL_DEEP, (0.12, 0.42, 0.58), emit_strength=0.6, core_alpha=0.08)
    m_bg_c = make_glow_mat("BgCore2", (0.06, 0.30, 0.42), strength=0.45)

    # Open cutaway nuclear shell cradling the hero helix
    env = make_organic_cell("NucCutaway2", (0, 0.15, 0.45), 1.95, 1.95, 2.05, open_cut=True, seed=6, m_mem=m_env)
    dna, _ = make_dna_helix(
        "HeroDNA2", (0, 0.0, 0.45), height=3.85, radius=0.48, turns=1.65, rungs=20,
        strand_r=0.058, m_strand_a=m_sa, m_strand_b=m_sb, m_rung_a=m_ra, m_rung_b=m_rb
    )
    pose(dna, 0.0, deg=(8, -6, -30), scale=0.92)
    pose(dna, s.u, deg=(4, 0, 42), scale=1.02)
    pose(dna, 1.0, deg=(0, 5, 128), scale=1.06)
    smooth_interp(dna, "LINEAR")

    pose(env, 0.0, deg=(0, 0, -14))
    pose(env, 1.0, deg=(0, 0, 12))

    make_bg_atmosphere_cells(7, seed=41, m_mem=m_bg_m, m_core=m_bg_c, z_range=(-1.0, 3.8))

    pose(cam, 0.0, pos=(-1.4, -10.8, 1.65), target=(0, 0, 0.45))
    pose(cam, 1.0, pos=(0.45, -7.2, 0.78), target=(0, 0, 0.48))
    smooth_interp(cam, "BEZIER")
    focus_on(dna, lens_mm=56, fstop=3.8)


def _shot_3_dna_copying(s):
    """11.08-15.86: Replisome enzyme ring glides along helix creating a copy + organelles."""
    setup_world_and_lights(scene, target=(0, 0, 0.35), key_watts=420, rim_watts=660, fill_watts=140)
    make_slide_stage(z=-2.3, warm=0.0, reticle=True, debris_count=20, seed=15)

    m_sa = make_bio_solid_mat("StrandA3", (0.08, 0.70, 0.90), rough=0.18, sss=0.3, emit_col=CYAN_RIM, emit_strength=1.1, coat=0.8)
    m_sb = make_bio_solid_mat("StrandB3", (0.96, 0.56, 0.16), rough=0.18, sss=0.3, emit_col=GOLD_ENERGY, emit_strength=1.2, coat=0.8)
    m_ra = make_glow_mat("RungA3", (0.28, 0.92, 0.98), strength=2.6)
    m_rb = make_glow_mat("RungB3", (1.0, 0.70, 0.22), strength=2.4)
    m_metal = make_metal_mat("EnzymeMetal3", (0.58, 0.68, 0.78), rough=0.20, metal=0.92)
    m_accent = make_glow_mat("EnzymeGlow3", ORANGE_HERO, strength=3.6)

    # Parent helix unzipping upward
    parent_dna, _ = make_dna_helix(
        "ParentDNA3", (-0.52, 0.0, 0.42), height=4.4, radius=0.42, turns=1.8, rungs=22,
        strand_r=0.052, m_strand_a=m_sa, m_strand_b=m_sb, m_rung_a=m_ra, m_rung_b=m_rb,
        unzip_from=0.52, unzip_spread=0.62
    )
    pose(parent_dna, 0.0, deg=(0, 0, -25))
    pose(parent_dna, 1.0, deg=(0, 0, 95))
    smooth_interp(parent_dna, "LINEAR")

    # Daughter copy emerging beside it
    copy_dna, _ = make_dna_helix(
        "CopyDNA3", (0.98, 0.28, 0.42), height=4.1, radius=0.38, turns=1.7, rungs=20,
        strand_r=0.048, m_strand_a=m_sa, m_strand_b=m_sb, m_rung_a=m_ra, m_rung_b=m_rb,
        twist_offset=0.85
    )
    pose(copy_dna, 0.0, scale=(0.45, 0.45, 0.15), deg=(0, 0, 20), pos=(0.45, 0.22, -0.55))
    pose(copy_dna, s.u, scale=(0.92, 0.92, 0.78), deg=(0, 0, 65), pos=(0.88, 0.26, 0.18))
    pose(copy_dna, 1.0, scale=(1.0, 1.0, 1.0), deg=(0, 0, 130), pos=(0.96, 0.28, 0.42))

    # Multi-part enzymatic replisome clamp gliding upward along the fork
    ring = make_replisome_ring("Replisome3", (-0.52, 0.0, -0.65), radius=0.72, m_metal=m_metal, m_accent=m_accent)
    pose(ring, 0.0, pos=(-0.52, 0.0, -0.95), deg=(0, 0, 0))
    pose(ring, s.u, pos=(-0.52, 0.0, 0.42), deg=(0, 0, 110))
    pose(ring, 1.0, pos=(-0.52, 0.0, 1.65), deg=(0, 0, 230))
    smooth_interp(ring, "LINEAR")

    # Duplicating cellular organelles floating smoothly around
    m_mito_o = make_bio_solid_mat("MitoOut3", (0.82, 0.42, 0.18), rough=0.32, sss=0.4, emit_col=GOLD_ENERGY, emit_strength=0.35)
    m_mito_i = make_glow_mat("MitoIn3", GOLD_ENERGY, strength=2.4)
    for k, (sx, sy, sz, ex, ey, ez) in enumerate([
        (-1.45, 0.55, -0.45, -1.72, 0.55, 0.15),
        (1.55, -0.25, -0.95, 1.80, -0.25, -0.15),
    ]):
        mito = make_mitochondrion(f"Mito3_{k}", (sx, sy, sz), (20, 32, -18), 0.72, m_mito_o, m_mito_i)
        pose(mito, 0.0, pos=(sx, sy, sz), scale=0.65)
        pose(mito, 1.0, pos=(ex, ey, ez), scale=0.95)

    pose(cam, 0.0, pos=(-2.1, -10.4, -0.15), target=(0.15, 0, 0.25))
    pose(cam, 1.0, pos=(1.45, -9.2, 1.35), target=(0.2, 0.1, 0.55))
    smooth_interp(cam, "BEZIER")
    focus_on(ring, lens_mm=54, fstop=4.2)


def _shot_4_identical_overhead(s):
    """15.86-19.44: High overhead symmetry shot of two identical cyan bacteria."""
    setup_world_and_lights(scene, target=(0, 0, -1.1), key_pos=(3.5, -2.5, 7.5), key_watts=460, rim_watts=420, fill_watts=160)
    make_slide_stage(z=-1.6, warm=0.0, reticle=True, debris_count=34, seed=27)

    m_shell = make_membrane_mat("BacShell4", CYAN_CORE, CYAN_RIM, emit_strength=2.0, core_alpha=0.16)
    m_core = make_glow_mat("BacCore4", CYAN_RIM, strength=3.0)

    b1 = make_bacterium("CloneLeft4", (-1.05, 0.0, -1.05), (90, 0, 12), length=2.05, radius=0.42, m_shell=m_shell, m_core=m_core, seed=4)
    b2 = make_bacterium("CloneRight4", (1.05, 0.0, -1.05), (90, 0, 12), length=2.05, radius=0.42, m_shell=m_shell, m_core=m_core, seed=4)

    # Identical drifting motion reinforces "हूबहू कॉपी"
    pose(b1, 0.0, pos=(-0.78, -0.1, -1.05), deg=(90, 0, 8))
    pose(b1, 1.0, pos=(-1.25, 0.15, -1.05), deg=(90, 0, 14))
    pose(b2, 0.0, pos=(0.78, -0.1, -1.05), deg=(90, 0, 8))
    pose(b2, 1.0, pos=(1.25, 0.15, -1.05), deg=(90, 0, 14))

    # Overhead camera descends slowly for dramatic tension
    pose(cam, 0.0, pos=(0.0, -1.1, 8.8), target=(0, 0, -1.05))
    pose(cam, 1.0, pos=(0.0, -0.75, 6.8), target=(0, 0, -1.05))
    smooth_interp(cam, "BEZIER")
    focus_on(b1, lens_mm=45, fstop=5.0)


def _shot_5_variation_macro(s):
    """19.44-23.94: Tight macro along DNA ladder; single rung shifts to glowing orange on वेरिएशन."""
    setup_world_and_lights(scene, target=(0, 0, 0.35), key_watts=380, rim_watts=680, fill_watts=120)
    make_slide_stage(z=-2.5, warm=0.08, reticle=False, debris_count=16, seed=33)

    m_sa = make_bio_solid_mat("StrandA5", (0.08, 0.68, 0.88), rough=0.18, sss=0.3, emit_col=CYAN_RIM, emit_strength=1.0, coat=0.82)
    m_sb = make_bio_solid_mat("StrandB5", (0.12, 0.56, 0.78), rough=0.18, sss=0.3, emit_col=CYAN_RIM, emit_strength=0.95, coat=0.82)
    m_ra = make_glow_mat("RungA5", (0.28, 0.90, 0.98), strength=2.3)
    m_rb = make_glow_mat("RungB5", (0.16, 0.72, 0.88), strength=2.0)
    m_var = make_glow_mat("VarRung5", ORANGE_HERO, strength=1.6)

    # Variant rung index right at center height
    dna, var_parts = make_dna_helix(
        "MacroDNA5", (0, 0, 0.35), height=4.6, radius=0.58, turns=1.35, rungs=18,
        strand_r=0.068, m_strand_a=m_sa, m_strand_b=m_sb, m_rung_a=m_ra, m_rung_b=m_rb,
        variant_idx=9, m_variant=m_var, twist_offset=0.25
    )
    # Pulse the single variant base-pair intensely right on "वेरिएशन"
    animate_emission(m_var, [(0.0, 1.0), (s.u - 0.14, 1.2), (s.u, 6.2), (s.u + 0.16, 4.8), (1.0, 3.8)], s)
    pose(dna, 0.0, deg=(0, 0, -18))
    pose(dna, 1.0, deg=(0, 0, 22))
    smooth_interp(dna, "LINEAR")

    # Angled delicate glowing halo ring around the mutated node (never a flat horizontal bar)
    bpy.ops.mesh.primitive_torus_add(major_segments=96, minor_segments=16, major_radius=0.72, minor_radius=0.011, location=(0, 0, 0.48))
    halo = bpy.context.object
    halo.rotation_euler = (math.radians(24), math.radians(-18), 0)
    m_halo = make_glow_mat("VarHalo5", ORANGE_HERO, strength=0.0)
    halo.data.materials.append(m_halo)
    animate_emission(m_halo, [(0.0, 0.0), (s.u - 0.08, 0.0), (s.u + 0.02, 2.8), (1.0, 1.6)], s)
    pose(halo, s.u - 0.08, scale=0.65)
    pose(halo, 1.0, scale=1.22)

    pose(cam, 0.0, pos=(-0.55, -6.4, -0.35), target=(0, 0, 0.25))
    pose(cam, s.u, pos=(0.22, -5.2, 0.48), target=(0, 0, 0.48))
    pose(cam, 1.0, pos=(0.42, -5.6, 0.62), target=(0, 0, 0.48))
    smooth_interp(cam, "BEZIER")
    focus_on(var_parts[0] if var_parts else dna, lens_mm=72, fstop=3.4)


def _shot_6_drastic_collapse(s):
    """23.94-26.20: Broken mismatched helix crashes; cell deflates and dims on मार."""
    setup_world_and_lights(scene, target=(0, 0, -0.25), key_watts=320, rim_watts=460, fill_watts=85, heat=0.35)
    make_slide_stage(z=-1.65, warm=0.32, reticle=True, debris_count=26, seed=44)

    m_mem = make_membrane_mat("DeadMem6", DEAD_SLATE, (0.68, 0.24, 0.14), emit_strength=2.0, core_alpha=0.16, bump_scale=12.0, bump_dist=0.04)
    m_bad = make_glow_mat("BadHelix6", (1.0, 0.18, 0.08), strength=3.4)
    m_dim = make_bio_solid_mat("DimStrand6", (0.28, 0.14, 0.14), rough=0.52, sss=0.1, emit_col=(0.8, 0.16, 0.06), emit_strength=0.6)

    cell = make_organic_cell("CollapseCell6", (0, 0, 0.05), 1.38, 1.38, 1.25, seed=17, m_mem=m_mem)
    pose(cell, 0.0, pos=(0, 0, 0.22), scale=(1.0, 1.0, 1.0), deg=(0, 0, 0))
    pose(cell, s.u, pos=(0, 0, -0.45), scale=(1.18, 1.12, 0.58), deg=(12, -8, 18))
    pose(cell, 1.0, pos=(0, 0, -0.82), scale=(1.28, 1.18, 0.36), deg=(18, -12, 26))

    # Fragmented helix inside splitting apart
    h1, _ = make_dna_helix("FragA6", (-0.2, 0, 0.35), height=1.8, radius=0.36, turns=0.9, rungs=8,
                           strand_r=0.048, m_strand_a=m_bad, m_strand_b=m_dim, m_rung_a=m_bad, m_rung_b=m_dim)
    h2, _ = make_dna_helix("FragB6", (0.3, 0, -0.15), height=1.5, radius=0.32, turns=0.8, rungs=7,
                           strand_r=0.044, m_strand_a=m_dim, m_strand_b=m_bad, m_rung_a=m_dim, m_rung_b=m_bad, twist_offset=1.4)
    pose(h1, 0.0, pos=(-0.12, 0, 0.35), deg=(6, 12, 0))
    pose(h1, 1.0, pos=(-0.95, 0.25, -0.58), deg=(55, 42, 70))
    pose(h2, 0.0, pos=(0.15, 0, 0.1), deg=(-8, -14, 25))
    pose(h2, 1.0, pos=(1.05, -0.2, -0.72), deg=(-48, 38, -65))

    animate_emission(m_mem, [(0.0, 2.2), (s.u, 0.75), (1.0, 0.22)], s)
    animate_emission(m_bad, [(0.0, 3.8), (s.u, 1.2), (1.0, 0.25)], s)

    pose(cam, 0.0, pos=(0.45, -8.8, 1.25), target=(0, 0, -0.1))
    pose(cam, 1.0, pos=(-0.32, -7.8, 0.62), target=(0, 0, -0.45))
    smooth_interp(cam, "BEZIER")
    focus_on(cell, lens_mm=54, fstop=4.2)


def _shot_7_heatwave_survival(s):
    """26.20-30.82: Heatwave hits 14 bacteria; cyan perish, 3 orange-core variants survive."""
    setup_world_and_lights(scene, target=(0, 0, -0.85), key_pos=(4.5, -3.5, 6.2), key_watts=480, rim_watts=620, fill_watts=140, heat=0.78)
    make_slide_stage(z=-1.6, warm=0.75, reticle=True, debris_count=32, seed=55)

    m_cyan_s = make_membrane_mat("CyanBac7", CYAN_CORE, CYAN_RIM, emit_strength=2.1, core_alpha=0.22)
    m_cyan_c = make_glow_mat("CyanCore7", CYAN_RIM, strength=2.6)
    m_var_s = make_membrane_mat("VarBac7", ORANGE_CORE, (1.0, 0.72, 0.26), emit_strength=2.8, core_alpha=0.28)
    m_var_c = make_glow_mat("VarCore7", (1.0, 0.74, 0.22), strength=4.2)
    m_wave = make_membrane_mat("HeatWave7", (1.0, 0.34, 0.04), (1.0, 0.56, 0.14), emit_strength=1.6, core_alpha=0.03)

    # Translucent shimmering thermal wave front sweeping across the liquid
    wave = make_organic_cell("ThermalFront7", (-5.5, 0.0, -0.65), 0.16, 6.5, 2.2, seed=42, m_mem=m_wave, segs=32, rings=24)
    pose(wave, 0.0, pos=(-5.8, 0.0, -0.65), scale=(1.0, 1.0, 1.0))
    pose(wave, s.u - 0.10, pos=(0.45, 0.0, -0.65), scale=(1.15, 1.0, 1.0))
    pose(wave, 1.0, pos=(6.4, 0.0, -0.65), scale=(1.0, 1.0, 1.0))
    smooth_interp(wave, "LINEAR")

    rng = random.Random(71)
    # 3 hero orange-core survivors placed cleanly in center-third for vertical crop
    survivor_coords = [(-0.72, -0.45), (0.68, -0.25), (0.04, 0.72)]
    for i, (x, y) in enumerate(survivor_coords):
        b = make_bacterium(f"Survivor7_{i}", (x, y, -0.82), (8, -6, rng.uniform(-35, 35)),
                           length=1.45, radius=0.31, m_shell=m_var_s, m_core=m_var_c, seed=10 + i)
        pose(b, 0.0, pos=(x, y, -0.82), scale=1.0)
        pose(b, s.u, pos=(x, y, -0.70), scale=1.08)
        pose(b, 1.0, pos=(x, y, -0.62), scale=1.14)

    # 11 uniform cyan bacteria around them shrinking/collapsing as heat passes
    cyan_coords = [
        (-1.85, -1.25), (1.72, -1.15), (-1.92, 0.45), (1.92, 0.65),
        (-0.95, 1.65), (1.15, 1.62), (-0.12, -1.52), (-2.65, -0.25),
        (2.55, -0.20), (-1.45, 2.35), (0.45, 2.45),
    ]
    for i, (x, y) in enumerate(cyan_coords):
        yaw = rng.uniform(-80, 80)
        b = make_bacterium(f"Cyan7_{i}", (x, y, -0.92), (82, 0, yaw),
                           length=1.35, radius=0.29, m_shell=m_cyan_s, m_core=m_cyan_c, seed=30 + i)
        pose(b, 0.0, pos=(x, y, -0.92), scale=1.0, deg=(82, 0, yaw))
        pose(b, s.u, pos=(x, y, -1.26), scale=(0.82, 0.62, 0.72), deg=(89, 14, yaw + 18))
        pose(b, 1.0, pos=(x, y, -1.38), scale=(0.68, 0.42, 0.56), deg=(90, 22, yaw + 28))

    animate_emission(m_cyan_c, [(0.0, 2.8), (s.u - 0.1, 2.0), (s.u + 0.1, 0.25), (1.0, 0.08)], s)
    animate_emission(m_cyan_s, [(0.0, 2.1), (s.u, 0.55), (1.0, 0.14)], s)
    animate_emission(m_var_c, [(0.0, 3.6), (s.u, 5.2), (1.0, 4.4)], s)

    pose(cam, 0.0, pos=(-0.45, -8.8, 5.2), target=(0, 0.25, -0.85))
    pose(cam, 1.0, pos=(0.35, -7.2, 4.1), target=(0, 0.25, -0.85))
    smooth_interp(cam, "BEZIER")
    focus_on(bpy.data.objects["Survivor7_0"], lens_mm=44, fstop=4.5)


def _shot_8_species_colony(s):
    """30.82-34.85: Orbiting pull-back as surviving orange variants multiply into a thriving colony."""
    setup_world_and_lights(scene, target=(0, 0, -0.7), key_pos=(4.0, -4.5, 5.8), key_watts=460, rim_watts=660, fill_watts=160, heat=0.55)
    make_slide_stage(z=-1.6, warm=0.52, reticle=True, debris_count=30, seed=64)

    m_var_s = make_membrane_mat("VarBac8", ORANGE_CORE, (1.0, 0.78, 0.30), emit_strength=2.6, core_alpha=0.26)
    m_var_c = make_glow_mat("VarCore8", (1.0, 0.74, 0.22), strength=3.8)

    rng = random.Random(88)
    # Center 3 seed survivors present from start
    cluster = [(-0.55, -0.35), (0.62, -0.22), (0.05, 0.65)]
    for i, (x, y) in enumerate(cluster):
        b = make_bacterium(f"CoreCol8_{i}", (x, y, -0.78), (rng.uniform(-12, 12), rng.uniform(-12, 12), rng.uniform(-45, 45)),
                           length=1.45, radius=0.31, m_shell=m_var_s, m_core=m_var_c, seed=10 + i)
        pose(b, 0.0, scale=0.95)
        pose(b, 1.0, scale=1.08)

    # New generation budding out smoothly across the warm slide
    new_pts = [
        (-1.45, -0.95), (1.42, -0.85), (-1.52, 0.62), (1.58, 0.78),
        (-0.88, 1.52), (0.98, 1.48), (0.02, -1.25), (-2.15, -0.05),
        (2.18, -0.08),
    ]
    for i, (tx, ty) in enumerate(new_pts):
        b = make_bacterium(f"NewCol8_{i}", (tx * 0.45, ty * 0.45, -0.82),
                           (rng.uniform(-18, 18), rng.uniform(-18, 18), rng.uniform(-80, 80)),
                           length=1.32, radius=0.28, m_shell=m_var_s, m_core=m_var_c, seed=50 + i)
        pose(b, 0.0, pos=(tx * 0.35, ty * 0.35, -0.88), scale=0.05)
        pose(b, min(0.95, 0.25 + i * 0.055), pos=(tx, ty, -0.80), scale=1.02)
        pose(b, 1.0, pos=(tx, ty, -0.78), scale=1.05)

    pose(cam, 0.0, pos=(-1.2, -7.2, 3.1), target=(0, 0.1, -0.75))
    pose(cam, 1.0, pos=(1.45, -10.2, 4.6), target=(0, 0.1, -0.75))
    smooth_interp(cam, "BEZIER")
    focus_on(bpy.data.objects["CoreCol8_0"], lens_mm=44, fstop=4.8)


def _shot_9_two_parents_question(s):
    """34.85-39.19: Two sculpted chromosomes (teal + orange-gold) drift toward center ring and hold."""
    setup_world_and_lights(scene, target=(0, 0, 0.45), key_watts=420, rim_watts=680, fill_watts=130)
    make_slide_stage(z=-2.1, warm=0.12, reticle=True, debris_count=20, seed=91)

    m_teal_arm = make_bio_solid_mat("ChrTeal9", (0.06, 0.60, 0.80), rough=0.24, sss=0.45, emit_col=CYAN_RIM, emit_strength=0.95, coat=0.72)
    m_teal_band = make_glow_mat("ChrTealBand9", CYAN_RIM, strength=3.4)
    m_org_arm = make_bio_solid_mat("ChrOrg9", (0.95, 0.36, 0.08), rough=0.24, sss=0.45, emit_col=ORANGE_HERO, emit_strength=1.05, coat=0.72)
    m_org_band = make_glow_mat("ChrOrgBand9", GOLD_ENERGY, strength=3.6)
    m_ring = make_membrane_mat("CenterCell9", (0.12, 0.28, 0.48), (0.65, 0.88, 1.0), emit_strength=1.9, core_alpha=0.08)

    # Central translucent empty cell silhouette sized generously for both chromosomes
    center = make_organic_cell("TargetCell9", (0, 0.15, 0.45), 1.92, 1.92, 1.88, seed=12, m_mem=m_ring)

    c_left = make_chromosome("ParentLeft9", (-2.0, 0, 0.45), (8, 14, -12), scale=0.68, m_arm=m_teal_arm, m_band=m_teal_band)
    c_right = make_chromosome("ParentRight9", (2.0, 0, 0.45), (-8, -14, 12), scale=0.68, m_arm=m_org_arm, m_band=m_org_band)

    pose(c_left, 0.0, pos=(-2.45, -0.1, 0.48), deg=(10, 18, -18))
    pose(c_left, s.u, pos=(-0.74, -0.02, 0.45), deg=(4, 8, -8))
    pose(c_left, 1.0, pos=(-0.58, 0.0, 0.45), deg=(2, 6, -5))

    pose(c_right, 0.0, pos=(2.45, 0.1, 0.42), deg=(-10, -18, 18))
    pose(c_right, s.u, pos=(0.74, 0.02, 0.45), deg=(-4, -8, 8))
    pose(c_right, 1.0, pos=(0.58, 0.0, 0.45), deg=(-2, -6, 5))

    # Background depth cells
    m_bg_m = make_membrane_mat("BgMem9", TEAL_DEEP, (0.14, 0.44, 0.62), emit_strength=0.6, core_alpha=0.08)
    m_bg_c = make_glow_mat("BgCore9", (0.08, 0.34, 0.48), strength=0.45)
    make_bg_atmosphere_cells(7, seed=99, m_mem=m_bg_m, m_core=m_bg_c)

    pose(cam, 0.0, pos=(0.0, -12.0, 1.5), target=(0, 0, 0.45))
    pose(cam, 1.0, pos=(0.0, -9.4, 0.96), target=(0, 0, 0.45))
    smooth_interp(cam, "BEZIER")
    focus_on(center, lens_mm=50, fstop=4.0)
