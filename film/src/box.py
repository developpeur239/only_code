"""box.py - the music box: walnut case, velvet-lined lid, brass bed plate, pinned cylinder, great gear, spring barrel,
steel comb with three broken teeth, winding key. Metres; the box is 12 x 8 x 4.5 cm. Returns the key positions."""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix
from bl import principled, node, box, cylinder, obj_from_bmesh

import score

W, D, H, T = .15, .11, .046, .006          # outer width, depth, height, wall thickness
CYL_C, CYL_R, CYL_L = Vector((0.0, .030, .021)), .0085, .064
NTEETH, PITCH = 18, .0032
COMB_Z, TIP_Y, BASE_Y = .0283, .0236, .0095   # the tooth tips sit where the pins pass (score.CONTACT)
X0 = -NTEETH * PITCH / 2                        # x of the left edge of tooth 0
BROKEN = score.BROKEN
SCALE = 1.5          # the box is modelled at 15 cm and shown at 22: the mouse needs room to work


def tooth_x(i):
    return X0 + (i + .5) * PITCH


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
    before = set(bpy.data.objects)
    wood, brs, stl, vel = walnut(), brass(), steel(), velvet()
    # the case: floor and four walls, softly bevelled
    box('floor', (W, D, T), (0, 0, T / 2), wood, .001)
    box('wall_front', (W, T, H), (0, -D / 2 + T / 2, H / 2), wood, .0012)
    box('wall_back', (W, T, H), (0, D / 2 - T / 2, H / 2), wood, .0012)
    box('wall_left', (T, D - 2 * T, H), (-W / 2 + T / 2, 0, H / 2), wood, .0012)
    box('wall_right', (T, D - 2 * T, H), (W / 2 - T / 2, 0, H / 2), wood, .0012)
    # the lid, hinged on the back edge, lined with green velvet
    hinge = bpy.data.objects.new('lid_hinge', None); bpy.context.collection.objects.link(hinge)
    hinge.location = (0, D / 2, H)
    lid = box('lid', (W, D, .008), (0, -D / 2, .004), wood, .0015); lid.parent = hinge
    lin = box('lid_velvet', (W - 2 * T, D - 2 * T, .0012), (0, -D / 2, -.0006), vel, .0004); lin.parent = hinge
    hinge.rotation_euler = (-math.radians(open_angle), 0, 0)
    # a velvet floor and the brass bed plate under the mechanism
    box('floor_velvet', (W - 2 * T, D - 2 * T, .001), (0, 0, T + .0005), vel)
    box('bed', (.1, .05, .0018), (0, .026, T + .002), brs, .0004)
    for sx in (-1, 1):
        box('bracket', (.0025, .012, .016), (sx * (CYL_L / 2 + .004), CYL_C.y, CYL_C.z - .006), brs, .0004)
    # the drum turns about x: cylinder, pins and great gear hang from one empty
    drum = bpy.data.objects.new('drum', None); bpy.context.collection.objects.link(drum); drum.location = CYL_C
    cyl = cylinder('cylinder', CYL_R, CYL_L, (0, 0, 0), brass('brass_cyl', .2), axis='X', segs=96); cyl.parent = drum
    # one pin for every note of the arrangement, at the angle score.py gives it
    bm = bmesh.new(); Rp = CYL_R + .00045
    for ev in score.events():
        if ev['s'] is None:
            continue
        a = score.pin_angle(ev['s'])        # from the top of the drum towards the comb (-y)
        g = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=.00026, radius2=.0002, depth=.0011)
        m = Matrix.Translation((tooth_x(ev['tooth']), -math.sin(a) * Rp, math.cos(a) * Rp)) @ Matrix.Rotation(a, 4, 'X')
        bmesh.ops.transform(bm, matrix=m, verts=g['verts'])
    pins = obj_from_bmesh('pins', bm, bpy.data.materials['brass_cyl'], True); pins.parent = drum
    bm = bmesh.new(); n = 72; rim = []
    for i in range(n * 2):
        r = .0128 if (i // 2) % 2 == 0 else .0116
        a = math.pi * i / n
        rim.append(bm.verts.new((0, math.cos(a) * r, math.sin(a) * r)))
    f = bm.faces.new(rim); ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(.0012, 0, 0), verts=[e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)])
    gear = obj_from_bmesh('gear', bm, brs); gear.location = (CYL_L / 2 + .0008, 0, 0); gear.parent = drum
    # the spring barrel, back right
    cylinder('barrel', .0085, .016, (.046, .03, .018), brs, axis='Z')
    # the comb: a steel block screwed to the bed; one object per tooth, pivoting at its root so it can ring
    box('comb_base', (NTEETH * PITCH + .006, .007, .0042), (0, BASE_Y - .0035, COMB_Z - .0005), stl, .0005)
    for sx in (-1, 0, 1):
        cylinder('screw', .0011, .0008, (sx * .022, BASE_Y - .0035, COMB_Z + .0019), brs, segs=24)
    teeth = []
    for i in range(NTEETH):
        L = TIP_Y - BASE_Y
        if i in BROKEN:
            L *= .3 + .1 * random.random()
        bm = bmesh.new(); g = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(PITCH * .82, L, .00055), verts=g['verts'])
        bmesh.ops.translate(bm, vec=(0, L / 2, 0), verts=g['verts'])
        if i in BROKEN:      # a jagged fracture at the broken end
            for v in g['verts']:
                if v.co.y > L - 1e-6:
                    v.co.y += (random.random() - .5) * .0005
        ob = obj_from_bmesh('tooth%02d' % i, bm, stl); ob.location = (tooth_x(i), BASE_Y, COMB_Z)
        bv = ob.modifiers.new('bevel', 'BEVEL'); bv.width = .00012; bv.segments = 2
        teeth.append(ob)
    # the winding key on the right wall: a shaft and a brass butterfly that turns about x
    key = bpy.data.objects.new('key', None); bpy.context.collection.objects.link(key); key.location = (W / 2 + .004, .004, .018)
    cylinder('key_shaft', .0012, .008, (0, 0, 0), brs, axis='X').parent = key
    bm = bmesh.new()
    for sy in (-1, 1):
        g = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=1)
        bmesh.ops.scale(bm, vec=(.0012, .007, .0045), verts=g['verts'])
        bmesh.ops.translate(bm, vec=(.0045, sy * .0055, 0), verts=g['verts'])
    obj_from_bmesh('key_wings', bm, brs, True).parent = key
    top = bpy.data.objects.new('musicbox', None); bpy.context.collection.objects.link(top); top.scale = (SCALE,) * 3
    for ob in set(bpy.data.objects) - before:
        if ob.parent is None and ob is not top:
            ob.parent = top
    return {'teeth': teeth, 'drum': drum, 'key': key, 'hinge': hinge, 'size': (W, D, H), 'top': top}
