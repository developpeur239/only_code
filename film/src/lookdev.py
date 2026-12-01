"""lookdev.py - one still of the music box on its table at night: candle off-left, blue window, blurred tree lights.
Usage: python lookdev.py OUT.png [spp] [pct]"""
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from bl import reset, render_setup, principled, emission, node, box, cylinder, look_at
import box as musicbox


def table():
    m = principled('table_oak', rough=.45)
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    tc = node(nt, 'ShaderNodeTexCoord')
    mp = node(nt, 'ShaderNodeMapping'); mp.inputs['Scale'].default_value = (4, 40, 4)
    wv = node(nt, 'ShaderNodeTexWave', Scale=2.0, Distortion=6.0, Detail=3.0)
    ramp = node(nt, 'ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (.12, .06, .028, 1); ramp.color_ramp.elements[1].color = (.3, .16, .075, 1)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs[0], wv.inputs['Vector'])
    nt.links.new(wv.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
    box('table', (1.2, .8, .03), (0, .15, -.015), m, .002)


def window():
    # a big cool emitter far behind, crossed by a dark frame, with snowflakes in front of it
    sky = emission('night', (.25, .42, .9), 1.4)
    box('window', (.9, .01, .6), (.12, .55, .25), sky)
    frame = principled('frame', base=(.03, .03, .035), rough=.6)
    box('mullion_v', (.025, .02, .62), (.12, .54, .25), frame)
    box('mullion_h', (.92, .02, .025), (.12, .54, .27), frame)
    snow = emission('snow', (.85, .9, 1.0), 3.0)
    random.seed(3)
    for i in range(140):
        s = random.uniform(.0015, .004)
        b = box('flake', (s, s, s), (random.uniform(-.3, .55), random.uniform(.45, .52), random.uniform(-.02, .55)), snow)


def tree_lights():
    random.seed(11)
    cols = [(1.0, .62, .25), (1.0, .45, .15), (1.0, .8, .45)]
    for i in range(26):
        a = random.uniform(0, 2 * math.pi); h = random.uniform(0, .5); r = .22 * (1 - h / .55)
        m = emission('bulb%d' % i, random.choice(cols), random.uniform(15, 40))
        b = cylinder('bulb', .004, .006, (-.35 + r * math.cos(a), .45 + r * math.sin(a) * .4, .02 + h), m, segs=12)


def lights():
    # the candle: small, warm, off-left and a little in front
    bpy.ops.object.light_add(type='POINT', location=(-.22, -.12, .14))
    c = bpy.context.object; c.data.energy = 9.0; c.data.color = (1.0, .58, .25); c.data.shadow_soft_size = .012
    # a faint warm bounce so the shadows are not black
    bpy.ops.object.light_add(type='AREA', location=(-.1, -.35, .12))
    f = bpy.context.object; f.data.energy = .6; f.data.size = .3; f.data.color = (1.0, .7, .45); look_at(f, (0, 0, .03))
    # window rim light: cool, from behind
    bpy.ops.object.light_add(type='AREA', location=(.15, .4, .22))
    r = bpy.context.object; r.data.energy = 2.5; r.data.size = .4; r.data.color = (.45, .6, 1.0); look_at(r, (0, 0, .03))
    w = bpy.data.worlds.new('w'); w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (.004, .006, .014, 1)
    bpy.context.scene.world = w


def camera(loc=(.07, -.16, .1), target=(0, .002, .026), lens=60, fstop=2.8):
    bpy.ops.object.camera_add(location=loc)
    cam = bpy.context.object; look_at(cam, target)
    cam.data.lens = lens; cam.data.sensor_width = 36
    cam.data.dof.use_dof = True; cam.data.dof.focus_distance = (Vector(target) - Vector(loc)).length
    cam.data.dof.aperture_fstop = fstop; cam.data.clip_start = .005
    bpy.context.scene.camera = cam
    return cam


if __name__ == '__main__':
    out = os.path.abspath(sys.argv[1]); spp = int(sys.argv[2]) if len(sys.argv) > 2 else 32
    pct = int(sys.argv[3]) if len(sys.argv) > 3 else 100
    sc = reset(); render_setup(sc, spp, pct)
    musicbox.build(); table(); window(); tree_lights(); lights()
    shot = os.environ.get('SHOT', 'wide')
    if shot == 'wide':
        camera((.13, -.27, .105), (0, .015, .035), 50, 4.0)
    else:
        camera((.03, -.06, .06), (-.004, -.004, .028), 70, 8.0)
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print('wrote', out)
