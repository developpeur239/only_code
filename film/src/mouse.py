"""mouse.py - the mouse: a metaball body melted into one mesh, grey-brown fur (particle hair with children), translucent
pink ears, glossy eyes, nose, paws, a long tail and whiskers. Built in its own frame: feet on z=0, nose towards -Y,
6 cm from nose to rump. build() returns the root empty; everything is parented to it."""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix
from bl import principled, node, obj_from_bmesh

S = 1.0  # global scale knob


def skin_pink():
    m = principled('mouse_skin', base=(.78, .42, .4), rough=.45, **{'Subsurface Weight': .25, 'Subsurface Radius': (.001, .0004, .0003), 'Subsurface Scale': 1.0})
    return m


def ear_mat():
    m = principled('mouse_ear', base=(.7, .33, .32), rough=.5, **{'Subsurface Weight': .35, 'Subsurface Radius': (.0008, .0003, .0002), 'Subsurface Scale': 1.0})
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    # thin veins and a darker rim
    nz = node(nt, 'ShaderNodeTexNoise', Scale=800.0, Detail=3.0)
    mix = node(nt, 'ShaderNodeMix', _data_type='RGBA', A=(.7, .34, .32, 1), B=(.5, .22, .22, 1))
    nt.links.new(nz.outputs['Fac'], mix.inputs['Factor']); nt.links.new(mix.outputs['Result'], p.inputs['Base Color'])
    return m


def eye_mat():
    return principled('mouse_eye', base=(.004, .003, .003), rough=.05, **{'Coat Weight': 1.0, 'Coat Roughness': .0})


def fur_mat():
    m = bpy.data.materials.new('mouse_fur'); m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    h = node(nt, 'ShaderNodeBsdfHairPrincipled')
    h.parametrization = 'MELANIN'
    h.inputs['Melanin'].default_value = .5; h.inputs['Melanin Redness'].default_value = .22
    h.inputs['Roughness'].default_value = .32; h.inputs['Radial Roughness'].default_value = .5
    h.inputs['Random Color'].default_value = .25; h.inputs['Random Roughness'].default_value = .2
    # lighter tips: the melanin falls along the strand
    info = node(nt, 'ShaderNodeHairInfo')
    mr = node(nt, 'ShaderNodeMapRange', **{'To Min': .62, 'To Max': .32})
    nt.links.new(info.outputs['Intercept'], mr.inputs['Value']); nt.links.new(mr.outputs['Result'], h.inputs['Melanin'])
    o = node(nt, 'ShaderNodeOutputMaterial'); nt.links.new(h.outputs[0], o.inputs[0])
    return m


def whisker_mat():
    m = bpy.data.materials.new('mouse_whisker'); m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    h = node(nt, 'ShaderNodeBsdfHairPrincipled'); h.parametrization = 'MELANIN'
    h.inputs['Melanin'].default_value = .1; h.inputs['Roughness'].default_value = .2
    o = node(nt, 'ShaderNodeOutputMaterial'); nt.links.new(h.outputs[0], o.inputs[0])
    return m


# the body: (centre, half-axes, rotation about X in degrees)
BLOBS = [
    ((0, .005, .0125), (.0112, .019, .0108), -6),     # belly and back
    ((-.0062, .0135, .0088), (.0068, .0085, .0078), 0),  # haunches
    ((.0062, .0135, .0088), (.0068, .0085, .0078), 0),
    ((0, -.009, .0142), (.0085, .0105, .0088), 10),    # chest and shoulders
    ((-.0038, -.0165, .0042), (.0017, .002, .004), 0),   # forelegs
    ((.0038, -.0165, .0042), (.0017, .002, .004), 0),
    ((0, -.0215, .0198), (.0078, .0105, .0074), 14),   # skull
    ((0, -.0315, .0168), (.0045, .0065, .0042), 18),   # snout
    ((-.0048, -.0265, .0168), (.0042, .005, .004), 0), # cheeks
    ((.0048, -.0265, .0168), (.0042, .005, .004), 0),
]
EYES = [(-.0057, -.0275, .0222), (.0057, -.0275, .0222)]
EARS = [(-.0064, -.0185, .0262), (.0064, -.0185, .0262)]


def sdf(P, k=.0032):
    """signed distance to the body: ellipsoids melted together with a polynomial smooth minimum of width k"""
    import numpy as np
    d = None
    for c, ax, rx in BLOBS:
        R = np.array(Matrix.Rotation(math.radians(-rx), 3, 'X'))
        q = (P - np.array(c)) @ R.T / np.array(ax)
        e = (np.linalg.norm(q, axis=-1) - 1) * min(ax)
        if d is None:
            d = e
        else:
            h = np.clip(.5 + .5 * (e - d) / k, 0, 1)
            d = e * (1 - h) + d * h - k * h * (1 - h)
    return d


def body_mesh(res=.0004):
    import numpy as np
    from skimage.measure import marching_cubes
    lo, hi = np.array((-.016, -.045, -.002)), np.array((.016, .03, .032))
    n = np.ceil((hi - lo) / res).astype(int) + 1
    g = np.stack(np.meshgrid(*[lo[i] + res * np.arange(n[i]) for i in range(3)], indexing='ij'), -1)
    v, f, _, _ = marching_cubes(sdf(g), 0.0, spacing=(res,) * 3)
    v += lo
    me = bpy.data.meshes.new('mouse_body'); me.from_pydata(v.tolist(), [], f.tolist()); me.update()
    body = bpy.data.objects.new('mouse_body', me); bpy.context.collection.objects.link(body)
    for p in me.polygons:
        p.use_smooth = True
    sm = body.modifiers.new('smooth', 'SMOOTH'); sm.factor = .5; sm.iterations = 3
    return body


def fur_groups(body):
    """density: no fur round the eyes, the nose tip and the soles; length: short on the face, long on the back."""
    dens = body.vertex_groups.new(name='fur_density'); ln = body.vertex_groups.new(name='fur_length')
    for v in body.data.vertices:
        p = v.co
        d = 1.0
        for e in EYES:
            d = min(d, max(0.0, ((p - Vector(e)).length - .0024) / .0012))
        d = min(d, max(0.0, ((p - Vector((0, -.0375, .0168))).length - .0022) / .002))
        d = min(d, max(0.0, (p.z - .0012) / .002))
        dens.add([v.index], d, 'REPLACE')
        face = max(0.0, min(1.0, (-p.y - .014) / .02))           # 0 on the body, 1 at the snout
        ln.add([v.index], 1.0 - .45 * face, 'REPLACE')


def add_fur(body, count=12000, children=4, length=.0042):
    fur_groups(body)
    mod = body.modifiers.new('fur', 'PARTICLE_SYSTEM'); psys = mod.particle_system; ps = psys.settings
    ps.type = 'HAIR'; ps.count = count; ps.hair_length = length; ps.hair_step = 5
    ps.use_advanced_hair = True
    v = length / 4.0                           # advanced hair: the strand is about 4x the emission speed
    ps.normal_factor = v * .75; ps.factor_random = v * .12
    ps.object_align_factor = (0, v * .4, -v * .25)        # combed back towards the tail and a little down
    ps.child_type = 'INTERPOLATED'; ps.child_percent = 3; ps.rendered_child_count = children
    ps.child_radius = .0012; ps.clump_factor = .25; ps.clump_shape = .2
    ps.roughness_1 = .00012; ps.roughness_endpoint = .00025; ps.roughness_2 = .0002; ps.roughness_2_size = 1.0
    ps.child_length = 1.0; ps.child_length_threshold = .25
    ps.root_radius = 1.0; ps.tip_radius = 0.0; ps.radius_scale = .00005; ps.use_close_tip = True
    body.data.materials.append(principled('mouse_under', base=(.16, .12, .1), rough=.7))
    body.data.materials.append(bpy.data.materials['mouse_fur'])
    ps.material_slot = 'mouse_fur'
    psys.vertex_group_density = 'fur_density'; psys.vertex_group_length = 'fur_length'
    return psys


def ear(name, c, side, mat):
    """a cupped oval: a disc bent into a shallow spoon, thick at the root"""
    bm = bmesh.new(); n, rings = 32, 8
    R, Hh = .0068, .0074
    grid = []
    for r in range(rings + 1):
        row = []
        for k in range(n):
            a = 2 * math.pi * k / n; t = r / rings
            x, z = math.cos(a) * R * t, math.sin(a) * Hh * t
            y = .0022 * (1 - t * t) - .0022        # the cup
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for r in range(rings):
        for k in range(n):
            bm.faces.new((grid[r][k], grid[r][(k + 1) % n], grid[r + 1][(k + 1) % n], grid[r + 1][k]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    ob = obj_from_bmesh(name, bm, mat, True)
    sol = ob.modifiers.new('thick', 'SOLIDIFY'); sol.thickness = .00035
    ob.modifiers.new('sub', 'SUBSURF').levels = 1
    ob.location = c
    ob.rotation_euler = (math.radians(-8), math.radians(side * 14), math.radians(side * 28))
    return ob


def sphere(name, r, c, mat, scale=(1, 1, 1)):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=r)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    ob = obj_from_bmesh(name, bm, mat, True); ob.location = c
    return ob


def curve(name, pts, radii, mat, bevel=.001, res=6):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = bevel; cu.bevel_resolution = 3
    cu.resolution_u = res; cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1)
    for bp, p, r in zip(sp.bezier_points, pts, radii):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'; bp.radius = r
    ob = bpy.data.objects.new(name, cu); bpy.context.collection.objects.link(ob)
    if mat:
        cu.materials.append(mat)
    return ob


def build(fur=True, children=4):
    random.seed(5)
    skin, earm, eyem = skin_pink(), ear_mat(), eye_mat(); fur_mat(); wm = whisker_mat()
    root = bpy.data.objects.new('mouse', None); bpy.context.collection.objects.link(root)
    parts = [body_mesh()]
    if fur:
        add_fur(parts[0], children=children)
    for i, (c, s) in enumerate(zip(EARS, (-1, 1))):
        parts.append(ear('mouse_ear%d' % i, c, s, earm))
    for i, c in enumerate(EYES):
        parts.append(sphere('mouse_eye%d' % i, .0021, c, eyem, (1, .9, 1)))
    parts.append(sphere('mouse_nose', .0014, (0, -.0383, .0172), skin, (1.1, .9, .85)))
    # paws: small fingers splayed on the ground
    for sx in (-1, 1):
        for k in range(4):
            a = math.radians(-30 + 20 * k)
            parts.append(sphere('mouse_fpaw', .0008, (sx * .0042 + math.sin(a) * .0016 * sx, -.0175 - math.cos(a) * .0016, .0008), skin, (1, 1.6, .7)))
        parts.append(sphere('mouse_hfoot', .0018, (sx * .0085, .0145, .0009), skin, (.9, 3.0, .5)))
    # the tail: a long curl lying on the ground
    pts, radii = [], []
    for k in range(9):
        t = k / 8
        a = 1.2 * t * t
        pts.append((.012 * math.sin(a) * t * 2.2, .022 + .062 * t - .015 * t * t, .0045 * (1 - t) + .0007))
        radii.append(1.0 - .78 * t)
    parts.append(curve('mouse_tail', pts, radii, skin, .0016))
    # whiskers: thin curves fanning out of the snout
    for sx in (-1, 1):
        for k in range(6):
            a = math.radians(-25 + 11 * k + random.uniform(-4, 4)); L = random.uniform(.014, .02)
            o = Vector((sx * .0028, -.0345, .0165 + random.uniform(-.0008, .0008)))
            d = Vector((sx * math.cos(a) * .8, -.35, math.sin(a) * .5)).normalized()
            pts = [o, o + d * L * .5 + Vector((0, .002, 0)), o + d * L + Vector((0, .005, -.002))]
            parts.append(curve('mouse_whisker', [tuple(p) for p in pts], (1, .6, .15), wm, .00005, 4))
    for p in parts:
        p.parent = root
    return root
