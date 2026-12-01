"""film.py - the whole film as one Blender scene: set, box, mouse, props, six cameras cut by markers, and all the
animation, driven by score.py.

  python film.py still FRAME OUT.png [spp] [pct]        one frame
  python film.py render OUTDIR [first] [last] [spp] [pct]  frames as OUTDIR/f0001.png, skipping those already there
  python film.py audit [OUT.md]                         the automatic checks (pins vs notes, mouse vs walls, props)
"""
import sys, os, math, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix, Euler
from bl import reset, render_setup, principled, emission, node, box, cylinder, look_at, obj_from_bmesh
import score, mouse
import box as musicbox
S = musicbox.SCALE                                 # box geometry in world metres
BASE_Y, TIP_Y, COMB_Z = musicbox.BASE_Y * S, musicbox.TIP_Y * S, musicbox.COMB_Z * S
W, D, H, T = musicbox.W * S, musicbox.D * S, musicbox.H * S, musicbox.T * S


def tooth_x(i):
    return musicbox.tooth_x(i) * S


F = score.frame
FLOOR = T + .001 * S                               # top of the velvet floor inside the box
SLOT_L = TIP_Y - BASE_Y


# ================================================================== the set
def table():
    m = principled('table_oak', rough=.45)
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    tc = node(nt, 'ShaderNodeTexCoord')
    mp = node(nt, 'ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.5, 70, 6)   # long grain along x
    wv = node(nt, 'ShaderNodeTexNoise', Scale=3.0, Detail=8.0, Roughness=.55)
    ramp = node(nt, 'ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (.09, .045, .022, 1); ramp.color_ramp.elements[1].color = (.24, .13, .062, 1)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs[0], wv.inputs['Vector'])
    nt.links.new(wv.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
    box('table', (1.4, 1.0, .03), (0, .2, -.015), m, .002)


def window():
    sky = emission('night', (.12, .22, .62), .55)
    box('window', (1.1, .01, .75), (.05, .62, .3), sky)
    frame = principled('frame', base=(.03, .03, .035), rough=.6)
    box('mullion_v', (.025, .02, .78), (.05, .61, .3), frame)
    box('mullion_h', (1.12, .02, .025), (.05, .61, .33), frame)
    # snow: flakes fall in front of the glass the whole film long
    snow = emission('snow', (.85, .9, 1.0), .7)
    random.seed(3)
    for i in range(220):
        s = random.uniform(.0012, .003)
        x, y = random.uniform(-.5, .6), random.uniform(.52, .6)
        z0 = random.uniform(.0, 1.6); v = random.uniform(.035, .07)
        fl = box('flake', (s, s, s), (x, y, z0), snow)
        fl.keyframe_insert('location', frame=1)
        fl.location = (x + random.uniform(-.03, .03), y, z0 - v * score.FRAMES / score.FPS)
        fl.keyframe_insert('location', frame=score.FRAMES)
        for fc in fl.animation_data.action.fcurves if hasattr(fl.animation_data.action, 'fcurves') else []:
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
    return snow


def tree():
    """a dark tree far behind, only its lights read: warm bulbs, dim until the finale lights them one by one"""
    random.seed(11)
    cols = [(1.0, .62, .25), (1.0, .45, .15), (1.0, .8, .45)]
    bulbs = []
    for i in range(30):
        h = random.uniform(0, .55); a = random.uniform(0, 2 * math.pi); r = .2 * (1 - h / .6)
        m = emission('bulb%d' % i, random.choice(cols), 4.0)
        b = cylinder('bulb', .0028, .004, (.24 + r * math.cos(a), .5 + r * math.sin(a) * .4, .02 + h * .3), m, segs=12)
        bulbs.append((h, m))
    bulbs.sort(key=lambda b: b[0])   # light them from the bottom up
    return [m for _, m in bulbs]


def lights():
    bpy.ops.object.light_add(type='POINT', location=(-.24, -.14, .15))
    c = bpy.context.object; c.name = 'candle'; c.data.energy = 10.0; c.data.color = (1.0, .58, .25); c.data.shadow_soft_size = .012
    bpy.ops.object.light_add(type='AREA', location=(-.1, -.38, .13))
    f = bpy.context.object; f.data.energy = .7; f.data.size = .3; f.data.color = (1.0, .7, .45); look_at(f, (0, 0, .03))
    bpy.ops.object.light_add(type='AREA', location=(.15, .42, .24))
    r = bpy.context.object; r.data.energy = 2.5; r.data.size = .4; r.data.color = (.45, .6, 1.0); look_at(r, (0, 0, .03))
    # a low warm fill from the camera side, so the mouse is not a silhouette outside the box or close up
    bpy.ops.object.light_add(type='AREA', location=(.38, -.34, .16))
    o = bpy.context.object; o.name = 'fill_out'; o.data.energy = 2.2; o.data.size = .25; o.data.color = (1.0, .68, .42); look_at(o, (.15, 0, .04))
    bpy.ops.object.light_add(type='AREA', location=(.12, -.12, .22))
    o = bpy.context.object; o.name = 'fill_in'; o.data.energy = .5; o.data.size = .12; o.data.color = (1.0, .72, .46); look_at(o, (0, .01, .045))
    w = bpy.data.worlds.new('w'); w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (.004, .006, .014, 1)
    bpy.context.scene.world = w
    return c


# ================================================================== the three replacement teeth
def prop_needle():
    m = principled('needle', base=(.02, .09, .03), rough=.35, **{'Coat Weight': .5, 'Coat Roughness': .2})
    bm = bmesh.new(); n = 8; rings = []
    for k in range(9):
        t = k / 8; y = -.002 + (SLOT_L + .002) * t; r = .00042 * S * (1 - .75 * t * t)
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * j / n), y, r * .7 * math.sin(2 * math.pi * j / n))) for j in range(n)])
    for a, b in zip(rings, rings[1:]):
        for j in range(n):
            bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    return obj_from_bmesh('needle', bm, m, True)


def prop_tinsel():
    m = principled('tinsel', base=(1.0, .72, .3), metal=1.0, rough=.12)
    bm = bmesh.new(); prev = None; random.seed(4)
    for k in range(41):
        t = k / 40; y = -.002 + (SLOT_L + .002) * t; a = t * 7 * math.pi; w = .00075 * S
        dz = (random.random() - .5) * .00012
        row = [bm.verts.new((-w * math.cos(a), y, -w * math.sin(a) * .5 + dz)), bm.verts.new((w * math.cos(a), y, w * math.sin(a) * .5 + dz))]
        if prev:
            bm.faces.new((prev[0], prev[1], row[1], row[0]))
        prev = row
    ob = obj_from_bmesh('tinsel', bm, m, True)
    ob.modifiers.new('thick', 'SOLIDIFY').thickness = .00006
    return ob


def prop_frost():
    m = principled('frost', base=(.85, .93, 1.0), rough=.12, **{'Transmission Weight': 1.0, 'IOR': 1.31})
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    nz = node(nt, 'ShaderNodeTexNoise', Scale=3000.0, Detail=4.0)
    bump = node(nt, 'ShaderNodeBump', Strength=.4, Distance=.00005)
    nt.links.new(nz.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
    bm = bmesh.new(); random.seed(9); n = 6; rings = []
    for k in range(7):
        t = k / 6; y = -.002 + (SLOT_L + .002) * t; r = (.0009 * (1 - .85 * t) + .00005) * S
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * j / n + .3) * (1 + .3 * random.random()), y, r * .45 * math.sin(2 * math.pi * j / n))) for j in range(n)])
    for a, b in zip(rings, rings[1:]):
        for j in range(n):
            bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    return obj_from_bmesh('frost', bm, m, False)


# ================================================================== keyframe helpers
def ease_keys(ob, path, frames_values, index=-1, interp='BEZIER'):
    for f, v in frames_values:
        if index >= 0:
            getattr(ob, path)[index] = v
        else:
            setattr(ob, path, v)
        ob.keyframe_insert(path, index=index, frame=f)
    set_interp(ob, interp)


def fcurves(ob):
    ad = ob.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    if hasattr(act, 'fcurves'):
        return list(act.fcurves)
    out = []      # layered actions (Blender 4.4+): channelbags hold the curves
    for layer in act.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                out += list(cb.fcurves)
    return out


def set_interp(ob, interp):
    for fc in fcurves(ob):
        for k in fc.keyframe_points:
            k.interpolation = interp


# ================================================================== the mouse's poses (bone -> degrees about x, y, z)
BONES = list(mouse.BONES) + ['tail%d' % i for i in range(9)]


def P(**kw):
    d = {}
    for k, v in kw.items():
        d[k.replace('_L', '.L').replace('_R', '.R')] = v
    return d


TAILC = {'tail%d' % i: (0, 0, 10) for i in range(9)}
POSES = {
    'stand':  P(head=(5, 0, 0)),
    'crouch': P(hips=(6, 0, 0), spine=(8, 0, 0), chest=(10, 0, 0), head=(-25, 0, 0), arm_L=(-15, 0, 0), arm_R=(-15, 0, 0), leg_L=(-10, 0, 0), leg_R=(-10, 0, 0)),
    'sit':    P(hips=(-30, 0, 0), spine=(-12, 0, 0), head=(32, 0, 0), arm_L=(40, 0, 0), arm_R=(40, 0, 0), leg_L=(35, 0, 0), leg_R=(35, 0, 0)),
    'reach':  P(hips=(-30, 0, 0), spine=(-14, 0, 0), chest=(-6, 0, 0), head=(20, 0, 0), arm_L=(75, 0, 0), arm_R=(80, 0, 0), leg_L=(35, 0, 0), leg_R=(35, 0, 0)),
    'perch':  P(hips=(-4, 0, 0), spine=(10, 0, 0), chest=(14, 0, 0), head=(-8, 0, 0), arm_L=(-30, 0, 0), arm_R=(-30, 0, 0), leg_L=(5, 0, 0), leg_R=(5, 0, 0)),
    'pick':   P(hips=(-4, 0, 0), spine=(10, 0, 0), chest=(14, 0, 0), head=(-18, 0, 0), arm_L=(-30, 0, 0), arm_R=(-30, 0, 0), leg_L=(5, 0, 0), leg_R=(5, 0, 0)),
}


def pose(name, **over):
    d = dict(POSES[name]); d.update(P(**over)); return d


class Mouse:
    def __init__(self, root):
        self.root = root
        self.arm = [c for c in root.children if c.type == 'ARMATURE'][0]
        self.lids = [o for o in bpy.data.objects if o.name.startswith('mouse_lid')]

    def key(self, f, loc=None, rz=None, p=None, tail=None):
        if loc is not None:
            self.root.location = loc; self.root.keyframe_insert('location', frame=f)
        if rz is not None:
            self.root.rotation_euler = (0, 0, math.radians(rz)); self.root.keyframe_insert('rotation_euler', frame=f)
        if p is not None:
            full = {b: (0, 0, 0) for b in BONES}; full.update(tail if tail is not None else TAILC); full.update(p)
            for b, r in full.items():
                pb = self.arm.pose.bones[b]; pb.rotation_euler = [math.radians(a) for a in r]
                pb.keyframe_insert('rotation_euler', frame=f)

    def walk(self, f0, f1, p0, p1, rz, step=3):
        """scurry from p0 to p1: legs and arms swing in opposition, the body bobs, the tail sways"""
        n = max(1, round((f1 - f0) / step))
        for k in range(n + 1):
            f = f0 + (f1 - f0) * k / n; t = k / n; ph = 1 if k % 2 else -1
            loc = Vector(p0).lerp(Vector(p1), t) + Vector((0, 0, .0008 if k % 2 else 0))
            sw = 0 if k in (0, n) else 28 * ph
            self.key(f, loc=loc, rz=rz, p=pose('stand', leg_L=(sw, 0, 0), leg_R=(-sw, 0, 0), arm_L=(-sw, 0, 0), arm_R=(sw, 0, 0), spine=(3 * ph, 0, 0)),
                     tail={'tail%d' % i: (0, 0, 6 * ph * (i / 8)) for i in range(9)})

    def blink(self, f, close=4, hold=2):
        for lid in self.lids:
            ease_keys(lid, 'scale', [(f, .02), (f + close / 2, 1.0), (f + close / 2 + hold, 1.0), (f + close + hold, .02)], index=2)

    def close_eyes(self, f0, f1):
        for lid in self.lids:
            ease_keys(lid, 'scale', [(f0, .02), (f1, 1.0)], index=2)

    def paws(self):
        """world midpoint of the two front paws at the current frame"""
        mw = self.arm.matrix_world
        a, b = self.arm.pose.bones['arm.L'], self.arm.pose.bones['arm.R']
        return (mw @ a.tail + mw @ b.tail) / 2


# ================================================================== cameras
CAMS = {   # shot -> (start loc, end loc, start target, end target, lens, f-stop)
    'boite':        ((-.15, -.56, .26), (-.125, -.48, .235), (.03, .03, .04), (.025, .025, .04), 42, 5.6),
    'trou':         ((.036, .068, .056), (.032, .067, .055), (.0, .02, .043), (.0, .018, .044), 38, 8.0),
    'souris':       ((.17, -.15, .19), (.155, -.138, .178), (.0, .012, .045), (.008, .014, .046), 45, 8.0),
    'reparations':  ((.11, -.065, .15), (.105, -.06, .145), (.008, .024, .042), (.012, .024, .043), 60, 10.0),
    'cle':          ((.2, -.26, .07), (.195, -.25, .068), (.128, .0, .03), (.128, .0, .03), 60, 7.0),
    'stille_nacht': ((.05, -.4, .09), (.06, -.48, .105), (.12, .0, .045), (.12, .02, .05), 55, 5.6),
}


def cameras(sc):
    for name, f0, f1 in score.SHOTS:
        l0, l1, t0, t1, lens, fs = CAMS[name]
        cd = bpy.data.cameras.new('cam_' + name); cd.lens = lens; cd.sensor_width = 36; cd.clip_start = .004
        cd.dof.use_dof = True; cd.dof.aperture_fstop = fs
        cam = bpy.data.objects.new('cam_' + name, cd); bpy.context.collection.objects.link(cam)
        tgt = bpy.data.objects.new('tgt_' + name, None); bpy.context.collection.objects.link(tgt)
        cd.dof.focus_object = tgt
        c = cam.constraints.new('TRACK_TO'); c.target = tgt; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
        for f, l, t in ((f0, l0, t0), (f1, l1, t1)):
            cam.location = l; cam.keyframe_insert('location', frame=f)
            tgt.location = t; tgt.keyframe_insert('location', frame=f)
        mk = sc.timeline_markers.new(name, frame=f0); mk.camera = cam
        if f0 == 1:
            sc.camera = cam


# ================================================================== the build
def build(fur=True):
    sc = bpy.context.scene
    sc.render.fps = score.FPS; sc.frame_start, sc.frame_end = 1, score.FRAMES
    table(); window(); bulbs = tree(); lights()
    kit = musicbox.build()
    root = mouse.build(fur=fur)
    m = Mouse(root)
    props = {'needle': prop_needle(), 'tinsel': prop_tinsel(), 'frost': prop_frost()}
    cameras(sc)
    animate_box(kit, props, bulbs)
    animate_mouse(m, props)
    return sc, kit, m, props


def animate_box(kit, props, bulbs):
    drum, key, teeth = kit['drum'], kit['key'], kit['teeth']
    # the drum: one key a frame, its angle straight from the score's clock
    for f in range(1, score.FRAMES + 1):
        drum.rotation_euler = (-score.drum_angle((f - 1) / score.FPS), 0, 0)
        drum.keyframe_insert('rotation_euler', index=0, frame=f)
    set_interp(drum, 'LINEAR')
    # the teeth ring: a pin lifts the tip, lets go, and the tooth shivers back to rest
    by_tooth = {}
    for ev in score.events():
        if ev['heard'] != 'note':
            continue
        by_tooth.setdefault(ev['tooth'], []).append(score.frame(ev['t']))
    for i, frames in by_tooth.items():
        repl = score.BROKEN.get(i)
        for f in frames:
            ob = props[repl] if repl and (f - 1) / score.FPS >= score.REPAIRED_AT[i] else teeth[i]
            for df, a in ((-3, 0), (0, 2.2), (1, -1.3), (2, .8), (3, -.45), (4, .25), (6, 0)):
                ob.rotation_euler[0] = math.radians(a); ob.keyframe_insert('rotation_euler', index=0, frame=f + df)
    # the key turns twice while the mouse pushes it
    k0, k1 = F(score.KEY0), F(score.KEY1 - .4)
    ease_keys(key, 'rotation_euler', [(k0, 0), ((k0 + k1) / 2, -math.pi * 1.1), (k1, -math.pi * 2)], index=0)
    # the tree: dim until the finale, then each melody note lights two more bulbs
    fin = [e for e in score.events() if e['voice'] == 'melody' and e['heard'] == 'note' and e['t'] >= score.KEY1 - .01]
    for i, b in enumerate(bulbs):
        em = [n for n in b.node_tree.nodes if n.type == 'EMISSION'][0].inputs[1]
        k = min(i // 2, len(fin) - 1) if i // 2 < len(fin) else None
        em.default_value = 6.0; em.keyframe_insert('default_value', frame=1)
        if k is not None:
            f = F(fin[k]['t'])
            em.keyframe_insert('default_value', frame=f - 1)
            em.default_value = 28.0; em.keyframe_insert('default_value', frame=f + 3)
        else:
            em.keyframe_insert('default_value', frame=F(23.9))
            em.default_value = 28.0; em.keyframe_insert('default_value', frame=F(24.3))


OFF = (0, 0, -1.0)    # where the mouse waits when it is not in the shot
OFFX = .011           # the mouse works from the left of a gap, so the camera sees its paws in it


def animate_mouse(m, props):
    sc = bpy.context.scene
    # 1. la boîte: nowhere to be seen
    m.key(1, loc=OFF, rz=0, p=pose('stand'))
    m.key(96, loc=OFF, rz=0, p=pose('stand'))
    # 2. le trou: crouched low on the velvet beyond the comb, hidden by its steel bar; at the silent E the head comes up
    fy = BASE_Y - .0035 * S - .042    # in front of the comb, facing it
    low, up = (.004, fy, FLOOR - .006), (.004, fy, FLOOR)
    m.key(97, loc=low, rz=180, p=pose('crouch'))
    m.key(F(4.9), loc=low, rz=180, p=pose('crouch'))
    m.key(F(5.25), loc=up, rz=180, p=pose('sit', head=(30, 0, 0)))
    m.blink(F(6.0))
    m.key(F(7.0), loc=up, rz=180, p=pose('sit', head=(24, 0, 12)))
    m.key(192, loc=up, rz=180, p=pose('sit', head=(28, 0, -8)))
    # 3. la souris: it hops onto the comb's bar, creeps along it, feels each gap, the music dies, it looks round
    by = BASE_Y - .0035 * S; bz = COMB_Z + (-.0005 + .0021) * S      # top of the comb bar
    m.key(193, loc=up, rz=180, p=pose('sit', head=(28, 0, -8)))
    m.key(201, loc=(.004, fy + .004, FLOOR + .006), p=pose('crouch', head=(10, 0, 0)))
    m.key(205, loc=(.004, (fy + by) / 2, bz + .012), p=pose('stand', leg_L=(-40, 0, 0), leg_R=(-40, 0, 0), arm_L=(50, 0, 0), arm_R=(50, 0, 0)))
    m.key(209, loc=(.004, by, bz), p=pose('perch'))
    m.walk(211, 222, (.004, by, bz), (tooth_x(8) - OFFX, by, bz), 180, step=4)
    m.key(226, p=pose('perch', head=(-20, 0, 0)))
    m.key(231, p=pose('perch', head=(-22, 0, 0), arm_R=(-48, 0, 0)))          # a paw into the gap
    m.key(236, p=pose('perch', head=(-12, 0, 0)))
    m.walk(238, 250, (tooth_x(8) - OFFX, by, bz), (tooth_x(12.5) - OFFX, by, bz), 180, step=4)
    m.key(254, p=pose('perch', head=(-20, 0, 8)))
    m.key(259, p=pose('perch', head=(-22, 0, 8), arm_R=(-48, 0, 0), arm_L=(-46, 0, 0)))
    m.key(266, p=pose('perch', head=(-10, 0, 0)))
    m.key(276, p=pose('sit', head=(30, 0, 0)))
    m.key(284, p=pose('sit', head=(34, 0, -40)))     # the music has stopped: it looks round
    m.blink(286)
    m.key(293, p=pose('sit', head=(34, 0, 40)))
    m.key(300, p=pose('sit', head=(30, 0, 50)))
    # 4. les réparations: pick the piece up from the teeth, wedge it into the slot, pluck it
    m.key(301, loc=(tooth_x(8) - OFFX, by, bz), rz=165, p=pose('perch', head=(-6, 0, 0)))
    plan = []
    for (tooth, tp), name in zip(score.REPAIRS, ('needle', 'tinsel', 'frost')):
        plan.append((name, tooth, round(F(tp)), tooth_x(tooth)))
    fprev = 301
    for k, (name, tooth, fp, x) in enumerate(plan):
        f_pick, f_up, f_in = fp - 28, fp - 20, fp - 9
        if k:      # shuffle along to the next gap
            m.walk(fprev + 2, f_pick - 6, (plan[k - 1][3] - OFFX, by, bz), (x - OFFX, by, bz), 180, step=4)
        m.key(f_pick, loc=(x - OFFX, by, bz), rz=165, p=pose('pick', head=(-24, 0, 0)))
        m.key(f_up, p=pose('perch', head=(-10, 0, 0), arm_L=(-8, 0, 0), arm_R=(-8, 0, 0)))
        m.key(f_in, p=pose('perch', head=(-20, 0, 0), arm_L=(-34, 0, 0), arm_R=(-34, 0, 0)))
        m.key(fp - 3, p=pose('perch', head=(-16, 0, 0), arm_L=(-20, 0, 0), arm_R=(-6, 0, 0)))
        m.key(fp, p=pose('perch', head=(-22, 0, 0), arm_L=(-20, 0, 0), arm_R=(-40, 0, 0)))     # the pluck
        m.key(fp + 5, p=pose('perch', head=(0, 0, 0)))
        fprev = fp + 5
    m.key(422, p=pose('sit', head=(36, 0, -10)))
    m.blink(424)
    m.key(432, p=pose('sit', head=(34, 0, -20)))
    # 5a. la clé: outside on the table, the mouse leans into the butterfly key twice
    kx = W / 2 + (.004 + .0045) * S
    kpos = (kx + .016, .004, 0)
    m.key(433, loc=kpos, rz=-90, p=pose('reach', head=(10, 0, 0)))
    k0, k1 = F(score.KEY0), F(score.KEY1 - .4)
    for f, lean in ((k0 + 4, 1), ((k0 + k1) / 2, 0), ((k0 + k1) / 2 + 5, 1), (k1, 0)):
        m.key(f, loc=(kpos[0] - .004 * lean, kpos[1], 0), p=pose('reach', spine=(-14 + 18 * lean, 0, 0), chest=(-6 + 12 * lean, 0, 0), head=(10 - 12 * lean, 0, 0)))
    m.key(470, loc=kpos, p=pose('sit', head=(30, 0, 0)))
    # 5b. Stille Nacht: it sits on the table by the box, listens, and closes its eyes
    spos = (kx + .03, -.03, 0)
    m.key(471, loc=spos, rz=-60, p=pose('sit', head=(40, 0, 10)))
    m.key(F(22.0), loc=spos, rz=-60, p=pose('sit', head=(46, 0, 16), chest=(-4, 0, 0)))
    m.close_eyes(F(22.6), F(23.6))
    m.key(600, loc=spos, rz=-60, p=pose('sit', head=(50, 0, 22), chest=(-6, 0, 0)))
    hard_cuts(m)
    animate_props(m, props, plan)


def hard_cuts(m):
    """the key just before a cut holds until the cut, so nothing slides across shots"""
    cuts = [s[1] for s in score.SHOTS[1:]]
    for ob in [m.root, m.arm]:
        for fc in fcurves(ob):
            kps = sorted(fc.keyframe_points, key=lambda k: k.co.x)
            for a, b in zip(kps, kps[1:]):
                if any(a.co.x < c <= b.co.x for c in cuts) and b.co.x in cuts:
                    a.interpolation = 'CONSTANT'


def animate_props(m, props, plan):
    sc = bpy.context.scene
    lying = {}    # where each prop lies before the mouse takes it: on the velvet in front of its gap
    for name, tooth, fp, x in plan:
        ob = props[name]
        lie = Vector((x - .0075 * S, BASE_Y + .009 * S, COMB_Z + .0006 * S)); lie_rot = Euler((0, 0, math.radians(90)))
        slot = Vector((x, BASE_Y, COMB_Z)); slot_rot = Euler((0, 0, 0))
        f_pick, f_up, f_in = fp - 28, fp - 20, fp - 9
        # before shot 4 the props are not in the box; they appear lying there at its first frame
        ob.location = OFF; ob.keyframe_insert('location', frame=1); ob.keyframe_insert('location', frame=300)
        ob.location = lie; ob.rotation_euler = lie_rot
        for f in (301, f_pick + 2):
            ob.keyframe_insert('location', frame=f); ob.keyframe_insert('rotation_euler', frame=f)
        # carried: follow the paws, then slide into the slot (baked from the rig, frame by frame)
        for f in range(f_pick + 3, f_in + 1):
            sc.frame_set(f)
            w = max(0.0, min(1.0, (f - f_up) / (f_in - f_up)))
            w = w * w * (3 - 2 * w)
            p = m.paws().lerp(slot, w)
            ob.location = p; ob.rotation_euler = Euler((0, 0, math.radians(90) * (1 - w)))
            ob.keyframe_insert('location', frame=f); ob.keyframe_insert('rotation_euler', frame=f)
        ob.location = slot; ob.rotation_euler = slot_rot
        ob.keyframe_insert('location', frame=f_in + 1); ob.keyframe_insert('rotation_euler', frame=f_in + 1)
        for fc in fcurves(ob):
            for kp in fc.keyframe_points:
                if kp.co.x <= 301:
                    kp.interpolation = 'CONSTANT'


# ================================================================== audit
def audit(sc, kit, m, props, out):
    lines = ['# Audit automatique du film', '']
    # 1. every pin meets its tooth tip on the frame its note is heard
    drum = kit['drum']; bad = []; n = 0
    for ev in score.events():
        if ev['s'] is None or ev['t'] is None or ev['heard'] == 'never':
            continue
        f = round(score.frame(ev['t'])); sc.frame_set(f)
        a = score.pin_angle(ev['s']) + drum.rotation_euler[0]      # world angle of the pin now
        err = math.degrees(a - score.CONTACT); n += 1
        dt = err / math.degrees(score.OMEGA) * max(1e-3, 1.0)       # seconds of drum travel
        if abs(err) > math.degrees(score.OMEGA) / score.FPS * 1.01:
            bad.append((f, score.NAMES[ev['tooth']], round(err, 2)))
    lines += ['## Goupilles et notes', '', '%d goupilles vérifiées : à l\'image où la note sonne, la goupille est sur la pointe de sa dent à moins d\'une image près.' % n,
              ('**Écarts :** %s' % bad) if bad else 'Aucun écart.', '']
    # 2. the mouse never goes through the walls, the floor or the comb while it is in the box
    sc.frame_set(1)
    body = bpy.data.objects['mouse_body']
    ix0, ix1, iy0, iy1 = -W / 2 + T, W / 2 - T, -D / 2 + T, D / 2 - T
    worst = []
    for name, f0, f1 in score.SHOTS:
        if name not in ('trou', 'souris', 'reparations'):
            continue
        for f in range(f0, f1 + 1, 4):
            sc.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get(); ev = body.evaluated_get(dg); me = ev.to_mesh()
            import numpy as np
            co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
            M = np.array(body.matrix_world); P = co @ M[:3, :3].T + M[:3, 3]
            out_wall = float(max(0.0, (ix0 - P[:, 0]).max(), (P[:, 0] - ix1).max(), (iy0 - P[:, 1]).max(), (P[:, 1] - iy1).max()))
            under = float(max(0.0, (FLOOR - P[:, 2]).max())) if not (name == 'trou' and f < F(5.25)) else 0.0
            inside = (P[:, 1] > BASE_Y - .007 * S) & (P[:, 1] < TIP_Y) & (P[:, 2] > COMB_Z - .0025 * S) & (P[:, 2] < COMB_Z + .0003 * S) & (np.abs(P[:, 0]) < 9 * .0032 * S)
            comb = int(inside.sum()) if name != 'trou' else 0
            ev.to_mesh_clear()
            worst.append((round(out_wall * 1000, 1), round(under * 1000, 1), comb, f, name))
    w_wall = max(worst); w_floor = max(worst, key=lambda r: r[1]); w_comb = max(worst, key=lambda r: r[2])
    lines += ['## La souris dans la boîte', '', 'Échantillon : une image sur quatre des plans 2 à 4, tous les sommets du corps (sans la fourrure).', 'Au début du plan 2, la souris est volontairement tapie sous le niveau du plancher, cachée derrière la barre du peigne : ce plan est exclu du contrôle du plancher jusqu\'à ce qu\'elle se redresse (image %d).' % round(F(5.25)), '',
              '| contrôle | pire cas | image |', '|---|---|---|',
              '| sortie des parois (mm, la fourrure en cache ~4) | %.1f | %d |' % (w_wall[0], w_wall[3]),
              '| sous le plancher (mm) | %.1f | %d |' % (w_floor[1], w_floor[3]),
              '| sommets dans le peigne | %d | %d |' % (w_comb[2], w_comb[3]), '']
    # 3. each prop is in its slot when its note is plucked, and at every finale note of its tooth
    lines += ['## Les dents de remplacement', '', '| objet | dent | image | écart au logement (mm) |', '|---|---|---|---|']
    for tooth, tp in score.REPAIRS:
        name = score.BROKEN[tooth]; ob = props[name]
        fr = [score.frame(tp)] + [score.frame(e['t']) for e in score.events() if e['tooth'] == tooth and e['heard'] == 'note' and e['voice'] != 'pluck']
        for f in fr:
            sc.frame_set(round(f))
            d = (ob.matrix_world.translation - Vector((tooth_x(tooth), BASE_Y, COMB_Z))).length * 1000
            lines.append('| %s | %s | %d | %.2f |' % (name, score.NAMES[tooth], f, d))
    lines += ['', '## Plans', '', '| plan | images | caméra |', '|---|---|---|']
    for mk in sorted(sc.timeline_markers, key=lambda k: k.frame):
        lines.append('| %s | %d | %s |' % (mk.name, mk.frame, mk.camera.name))
    open(out, 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    mode = sys.argv[1]
    sc = reset()
    fur = os.environ.get('FUR', '1') == '1'
    sc_, kit, m, props = build(fur)
    if mode == 'audit':
        audit(sc, kit, m, props, sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), '..', 'qa', 'audit.md'))
    elif mode == 'stills':      # stills OUTDIR f1,f2,... [spp] [pct]
        outdir = os.path.abspath(sys.argv[2]); os.makedirs(outdir, exist_ok=True)
        spp = int(sys.argv[4]) if len(sys.argv) > 4 else 4; pct = int(sys.argv[5]) if len(sys.argv) > 5 else 25
        render_setup(sc, spp, pct)
        for f in [int(x) for x in sys.argv[3].split(',')]:
            sc.frame_set(f)
            for mk in sorted(sc.timeline_markers, key=lambda k: k.frame):
                if mk.frame <= f:
                    sc.camera = mk.camera
            sc.render.filepath = os.path.join(outdir, 'f%04d.png' % f); bpy.ops.render.render(write_still=True)
    elif mode == 'still':
        f = int(sys.argv[2]); spp = int(sys.argv[4]) if len(sys.argv) > 4 else 16; pct = int(sys.argv[5]) if len(sys.argv) > 5 else 50
        render_setup(sc, spp, pct); sc.frame_set(f)
        for mk in sorted(sc.timeline_markers, key=lambda k: k.frame):
            if mk.frame <= f:
                sc.camera = mk.camera
        sc.render.filepath = os.path.abspath(sys.argv[3]); bpy.ops.render.render(write_still=True)
    elif mode == 'render':
        outdir = os.path.abspath(sys.argv[2]); os.makedirs(outdir, exist_ok=True)
        f0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1; f1 = int(sys.argv[4]) if len(sys.argv) > 4 else score.FRAMES
        spp = int(sys.argv[5]) if len(sys.argv) > 5 else 16; pct = int(sys.argv[6]) if len(sys.argv) > 6 else 50
        step = int(os.environ.get('STEP', '1'))
        render_setup(sc, spp, pct)
        for f in range(f0, f1 + 1, step):
            p = os.path.join(outdir, 'f%04d.png' % f)
            if os.path.exists(p):
                continue
            sc.frame_set(f)
            for mk in sorted(sc.timeline_markers, key=lambda k: k.frame):
                if mk.frame <= f:
                    sc.camera = mk.camera
            sc.render.filepath = p + '.tmp.png'; bpy.ops.render.render(write_still=True)
            os.replace(p + '.tmp.png', p)
            print('frame', f, flush=True)
