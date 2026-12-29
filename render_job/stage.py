"""Blender 4+ driver. Run only with your own local art.py in a project directory."""
import bpy, json, sys, math, runpy
from pathlib import Path
from mathutils import Vector
from types import SimpleNamespace

def mat(name, color, metal=0, rough=.38):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color,1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    m.diffuse_color = (*color,1)
    return m

def surface(material, frequency=75.0, relief=.00025, variation=.12):
    tree=material.node_tree
    make, link=tree.nodes.new, tree.links.new
    shader=tree.nodes.get('Principled BSDF')
    coord,noise=make('ShaderNodeTexCoord'),make('ShaderNodeTexNoise')
    link(coord.outputs['Object'],noise.inputs['Vector'])
    noise.inputs['Scale'].default_value=frequency
    noise.inputs['Detail'].default_value=5
    noise.inputs['Roughness'].default_value=.66
    bump=make('ShaderNodeBump')
    bump.inputs['Distance'].default_value=relief
    bump.inputs['Strength'].default_value=.34
    link(noise.outputs['Fac'],bump.inputs['Height'])
    link(bump.outputs['Normal'],shader.inputs['Normal'])
    remap=make('ShaderNodeMapRange')
    r=shader.inputs['Roughness'].default_value
    remap.inputs['To Min'].default_value=max(.025,r-variation)
    remap.inputs['To Max'].default_value=min(1.,r+variation)
    link(noise.outputs['Fac'],remap.inputs['Value'])
    link(remap.outputs['Result'],shader.inputs['Roughness'])
    return material

def focus_on(obj,lens_mm=65,fstop=5.6):
    camera=bpy.context.scene.camera.data
    camera.lens=lens_mm
    camera.dof.focus_object=obj
    camera.dof.aperture_fstop=fstop
    camera.dof.use_dof=True

def solid(ob, material, bevel=0):
    ob.data.materials.append(material)
    if bevel:
        b = ob.modifiers.new('Edge','BEVEL')
        b.width,b.segments,b.harden_normals = bevel,6,True
        ob.modifiers.new('Normals','WEIGHTED_NORMAL')
    return ob

def box(pos, dims, m, bevel=.03):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
    ob = bpy.context.object
    ob.dimensions = dims
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return solid(ob,m,bevel)

def cyl(pos, r, depth, m, top=None, bevel=.015):
    bpy.ops.mesh.primitive_cone_add(vertices=128,radius1=r,radius2=r if top is None else top,depth=depth,location=pos)
    ob = bpy.context.object
    for p in ob.data.polygons:
        p.use_smooth = len(p.vertices)<=4
    return solid(ob,m,bevel)

def oval(pos, radii, m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96,ring_count=48,location=pos)
    ob = bpy.context.object
    ob.scale = radii
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    for p in ob.data.polygons:
        p.use_smooth = True
    return solid(ob,m)

def aim(ob, target):
    ob.rotation_euler = (Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()

def area(pos, target, watts, size, rgb=(1,1,1)):
    bpy.ops.object.light_add(type='AREA',location=pos)
    ob = bpy.context.object
    ob.data.energy,ob.data.shape,ob.data.size,ob.data.color = watts,'DISK',size,rgb
    aim(ob,target)
    return ob

def pose(ob, u, pos=None, deg=None, scale=None, target=None):
    frame = shot.lo+round(max(0,min(1,u))*(shot.frames-1))
    if pos is not None:
        ob.location = pos
        ob.keyframe_insert('location',frame=frame)
    if deg is not None:
        ob.rotation_euler = tuple(map(math.radians,deg))
    if target is not None:
        aim(ob,target)
    if target is not None or deg is not None:
        ob.keyframe_insert('rotation_euler',frame=frame)
    if scale is not None:
        ob.scale = (scale,)*3 if isinstance(scale,(int,float)) else scale
        ob.keyframe_insert('scale',frame=frame)
    return ob

def setup(t,s,preview):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    b = bpy.context.scene
    b.frame_start,b.frame_end = s.lo,s.hi-1
    b.frame_set(s.lo)
    r = b.render
    r.engine = 'CYCLES'
    r.resolution_x,r.resolution_y,r.fps = t['width'],t['height'],t['fps']
    r.resolution_percentage = 55 if preview else 100
    r.image_settings.file_format,r.image_settings.color_mode = 'PNG','RGB'
    r.use_persistent_data = True
    b.cycles.samples = 10 if preview else int(getattr(s,'samples',64))
    b.cycles.use_adaptive_sampling = True
    b.cycles.adaptive_threshold = .045 if preview else .012
    b.view_settings.view_transform = 'AgX'
    b.view_settings.exposure = float(getattr(s,'exposure',0))
    try:
        import _cycles
        b.cycles.use_denoising = bool(getattr(_cycles,"with_openimagedenoise",False))
    except ImportError:
        b.cycles.use_denoising = False
    b.cycles.max_bounces = 8
    b.world = bpy.data.worlds.new('Studio')
    b.world.use_nodes = True
    bg = b.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (.34,.40,.50,1)
    bg.inputs[1].default_value = .22
    bpy.ops.object.camera_add(location=(0,-8,3))
    b.camera = bpy.context.object
    b.camera.data.lens = 50
    aim(b.camera,(0,0,1))
    return b

def draw():
    global shot
    args = sys.argv[sys.argv.index('--')+1:]
    root = Path(args[0]).resolve()
    mode = args[1]
    if mode not in ('preview','motion','render'):
        raise ValueError('Choose preview, motion or render')
    prev = mode=='preview'
    out = root/({'preview':'proof','motion':'motion','render':'frames'}[mode])
    out.mkdir(exist_ok=True)
    t = json.loads((root/'timeline.json').read_text(encoding='utf-8'))
    select = {int(i) for i in args[2:]} or set(range(len(t['shots'])))
    if not select<=set(range(len(t['shots']))):
        raise ValueError('Unknown shot index')
    for data in t['shots']:
        if data['index'] not in select:
            continue
        shot = SimpleNamespace(**data,style=t['style'],fps=t['fps'])
        b = setup(t,shot,prev)
        api = {k:globals()[k] for k in 'mat surface focus_on solid box cyl oval aim area pose'.split()}
        api.update(bpy=bpy,cam=b.camera,scene=b,math=math,Vector=Vector,root=root)
        runpy.run_path(str(root/'art.py'),init_globals=api)['build'](shot)
        if mode!='render':
            checks=sorted({shot.lo,shot.key,(shot.lo+shot.hi)//2,shot.hi-1})
            if mode=='motion':
                length=min(shot.frames,max(2,round(.5*shot.fps)))
                first=max(shot.lo,min(shot.key-length//2,shot.hi-length))
                checks=range(first,first+length)
            for fr in checks:
                b.frame_set(fr)
                b.render.filepath = str(out/f'{fr:06}.png')
                bpy.ops.render.render(write_still=True)
        else:
            b.render.filepath = str(out/'######')
            bpy.ops.render.render(animation=True)

if __name__=='__main__':
    draw()
