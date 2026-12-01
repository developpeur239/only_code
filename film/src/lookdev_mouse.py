"""lookdev_mouse.py - the mouse on the table next to the music box, lit like the film.
Usage: python lookdev_mouse.py OUT.png [spp] [pct]   (env SHOT=close|onbox, FUR=0 to skip the fur)"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from bl import reset, render_setup
import box as musicbox, mouse
from lookdev import table, window, tree_lights, lights, camera

if __name__ == '__main__':
    out = os.path.abspath(sys.argv[1]); spp = int(sys.argv[2]) if len(sys.argv) > 2 else 32
    pct = int(sys.argv[3]) if len(sys.argv) > 3 else 100
    sc = reset(); render_setup(sc, spp, pct)
    musicbox.build(); table(); window(); tree_lights(); lights()
    m = mouse.build(fur=os.environ.get('FUR', '1') == '1', children=int(os.environ.get('KIDS', '4')))
    sc.cycles_curves.shape = os.environ.get('CURVES', 'THICK')
    if os.environ.get('POSE') == 'sit':   # sitting up on its haunches, head turned towards the camera, tail curled
        mouse.pose(m, hips=(-30, 0, 0), spine=(-12, 0, 0), chest=(0, 0, 0), head=(32, 0, -30),
                   **{'arm.L': (40, 0, 0), 'arm.R': (40, 0, 0), 'leg.L': (35, 0, 0), 'leg.R': (35, 0, 0)},
                   **{'tail%d' % i: (0, 0, 12) for i in range(9)})
    shot = os.environ.get('SHOT', 'close')
    if shot == 'close':   # on the table in front of the box, three-quarter view
        m.location = (-.075, -.055, 0); m.rotation_euler = (0, 0, math.radians(-35))
        sit = os.environ.get('POSE') == 'sit'
        camera((.0, -.3, .085 if sit else .075), (-.072, -.05 if sit else -.058, .028 if sit else .016), 85 if sit else 100, 11.0)
    else:                 # sitting on the comb base inside the box
        m.location = (-.012, -.016, .0298); m.rotation_euler = (0, 0, math.radians(200))
        camera((.06, -.17, .11), (-.01, -.012, .045), 65, 4.0)
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print('wrote', out)
