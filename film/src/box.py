"""box.py - the music box: walnut case, velvet-lined lid, brass bed plate, pinned cylinder, great gear, spring barrel,
steel comb with three broken teeth, winding key. Metres; the box is 12 x 8 x 4.5 cm. Returns the key positions."""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix
from bl import principled, node, box, cylinder, obj_from_bmesh

W, D, H, T = .12, .08, .045, .006          # outer width, depth, height, wall thickness
CYL_C, CYL_R, CYL_L = Vector((0.0, .010, .021)), .0085, .060
NTEETH, PITCH = 18, .0032
COMB_Z, TIP_Y, BASE_Y = .0278, .0006, -.0105
BROKEN = {5: 'si', 9: 'do', 12: 'mi'}       # tooth index -> the note it no longer plays


def walnut():
    m = principled('walnut', rough=.32, **{'Coat Weight': .9, 'Coat Roughness': .08})
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    tc = node(nt, 'ShaderNodeTexCoord')
    mp = node(nt, 'ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.5, 10, 10)
    nz = node(nt, 'ShaderNodeTexNoise', Scale=4.0, Detail=6.0, Roughness=.6)
    wv = node(nt, 'ShaderNodeTexWave', _bands_direction='Z', Scale=12.0, Distortion=7.0, Detail=6.0, **{'Detail Scale': 1.5})
    ramp = node(nt, 'ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (.045, .02, .009, 1); ramp.color_ramp.elements[1].color = (.11, .052, .024, 1)
    ramp.color_ramp.elements.new(.6).color = (.075, .034, .015, 1)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs[0], wv.inputs['Vector'])
    nt.links.new(wv.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
    bump = node(nt, 'ShaderNodeBump', Strength=.08, Distance=.0005)
    nt.links.new(nz.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
    return m


def brass(name='brass', rough=.24):
    m = principled(name, base=(.86, .64, .34), metal=1.0, rough=rough)
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    nz = node(nt, 'ShaderNodeTexNoise', Scale=900.0, Detail=8.0)
    mr = node(nt, 'ShaderNodeMapRange', **{'To Min': rough * .7, 'To Max': rough * 1.6})
    nt.links.new(nz.outputs['Fac'], mr.inputs['Value']); nt.links.new(mr.outputs['Result'], p.inputs['Roughness'])
    return m


def steel():
    return principled('steel', base=(.82, .83, .85), metal=1.0, rough=.22, **{'Anisotropic': .6})


def velvet():
    m = principled('velvet', base=(.012, .05, .026), rough=1.0, **{'Sheen Weight': 1.0, 'Sheen Roughness': .3, 'Sheen Tint': (.5, .9, .6)})
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    nz = node(nt, 'ShaderNodeTexNoise', Scale=300.0, Detail=4.0)
    cr = node(nt, 'ShaderNodeTexNoise', Scale=25.0, Detail=2.0)
    mix = node(nt, 'ShaderNodeMix', _data_type='RGBA', A=(.008, .035, .018, 1), B=(.02, .07, .035, 1))
    nt.links.new(cr.outputs['Fac'], mix.inputs['Factor']); nt.links.new(mix.outputs['Result'], p.inputs['Base Color'])
    bump = node(nt, 'ShaderNodeBump', Strength=.3, Distance=.0002)
    nt.links.new(nz.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
    return m


def build(open_angle=105):
    random.seed(7)
    wood, brs, stl, vel = walnut(), brass(), steel(), velvet()
    parts = []
    # the case: floor and four walls, softly bevelled
    parts.append(box('floor', (W, D, T), (0, 0, T / 2), wood, .001))
    parts.append(box('wall_front', (W, T, H), (0, -D / 2 + T / 2, H / 2), wood, .0012))
    parts.append(box('wall_back', (W, T, H), (0, D / 2 - T / 2, H / 2), wood, .0012))
    parts.append(box('wall_left', (T, D - 2 * T, H), (-W / 2 + T / 2, 0, H / 2), wood, .0012))
    parts.append(box('wall_right', (T, D - 2 * T, H), (W / 2 - T / 2, 0, H / 2), wood, .0012))
    # the lid, hinged on the back edge, lined with green velvet
    hinge = bpy.data.objects.new('lid_hinge', None); bpy.context.collection.objects.link(hinge)
    hinge.location = (0, D / 2, H)
    lid = box('lid', (W, D, .008), (0, -D / 2, .004), wood, .0015); lid.parent = hinge
    lin = box('lid_velvet', (W - 2 * T, D - 2 * T, .0012), (0, -D / 2, -.0006), vel, .0004); lin.parent = hinge
    hinge.rotation_euler = (-math.radians(open_angle), 0, 0)
    # a velvet floor and the brass bed plate
    box('floor_velvet', (W - 2 * T, D - 2 * T, .001), (0, 0, T + .0005), vel)
    box('bed', (.1, .062, .0018), (0, .001, T + .002), brs, .0004)
    # brackets that hold the cylinder
    for sx in (-1, 1):
        box('bracket', (.0025, .012, .016), (sx * (CYL_L / 2 + .004), CYL_C.y, CYL_C.z - .006), brs, .0004)
    # the cylinder and its pins: a pin under every tooth, in pseudo-random rows round the drum
    cyl = cylinder('cylinder', CYL_R, CYL_L, CYL_C, brass('brass_cyl', .2), axis='X', segs=96)
    bm = bmesh.new()
    for i in range(NTEETH):
        x = -CYL_L / 2 + .004 + (i + .5) * PITCH
        for k in range(64):
            if random.random() > .34:
                continue
            a = 2 * math.pi * k / 64 + random.random() * .02
            g = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=.00028, radius2=.00022, depth=.0011)
            m = Matrix.Translation(CYL_C + Vector((x, math.sin(a) * (CYL_R + .00045), math.cos(a) * (CYL_R + .00045)))) @ Matrix.Rotation(-a, 4, 'X')
            bmesh.ops.transform(bm, matrix=m, verts=g['verts'])
    obj_from_bmesh('pins', bm, bpy.data.materials['brass_cyl'], True)
    # the great gear at the right end of the drum
    bm = bmesh.new(); n = 72
    rim = []
    for i in range(n * 2):
        r = .0128 if (i // 2) % 2 == 0 else .0116
        a = math.pi * i / n
        rim.append(bm.verts.new((0, math.cos(a) * r, math.sin(a) * r)))
    f = bm.faces.new(rim); ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(.0012, 0, 0), verts=[e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)])
    gear = obj_from_bmesh('gear', bm, brs); gear.location = CYL_C + Vector((CYL_L / 2 + .0008, 0, 0))
    # spring barrel behind, left
    cylinder('barrel', .009, .016, (-.03, .026, .018), brs, axis='Z')
    # the comb: a steel block screwed to the bed, teeth reaching for the pins; three are broken
    box('comb_base', (NTEETH * PITCH + .006, .007, .0042), (CYL_C.x, BASE_Y - .0035, COMB_Z - .0005), stl, .0005)
    for sx in (-1, 0, 1):
        s = cylinder('screw', .0011, .0008, (CYL_C.x + sx * .022, BASE_Y - .0035, COMB_Z + .0019), brs, segs=24)
    bm = bmesh.new(); teeth = []
    for i in range(NTEETH):
        x = -CYL_L / 2 + .004 + (i + .5) * PITCH
        full = BASE_Y - TIP_Y
        L = full * (.32 + .1 * random.random()) if i in BROKEN else full
        g = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(PITCH * .82, L, .00055), verts=g['verts'])
        bmesh.ops.translate(bm, vec=(x, BASE_Y - L / 2, COMB_Z), verts=g['verts'])
        if i in BROKEN:      # a jagged fracture at the broken end
            for v in g['verts']:
                if v.co.y < BASE_Y - L + 1e-6:
                    v.co.y += (random.random() - .5) * .0005
        teeth.append({'i': i, 'x': x, 'tip': Vector((x, BASE_Y - L, COMB_Z)), 'broken': BROKEN.get(i)})
    tob = obj_from_bmesh('teeth', bm, stl)
    bv = tob.modifiers.new('bevel', 'BEVEL'); bv.width = .00012; bv.segments = 2
    # the winding key on the right wall: a shaft and a brass butterfly
    cylinder('key_shaft', .0012, .008, (W / 2 + .004, .004, .018), brs, axis='X')
    bm = bmesh.new()
    for sy in (-1, 1):
        g = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=1)
        bmesh.ops.scale(bm, vec=(.0012, .007, .0045), verts=g['verts'])
        bmesh.ops.translate(bm, vec=(W / 2 + .0085, .004 + sy * .0055, .018), verts=g['verts'])
    obj_from_bmesh('key_wings', bm, brs, True)
    return {'teeth': teeth, 'cyl': CYL_C, 'size': (W, D, H), 'hinge': hinge}
