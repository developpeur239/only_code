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
    shot = os.environ.get('SHOT', 'close')
    if shot == 'close':   # on the table in front of the box, three-quarter view
        m.location = (-.075, -.055, 0); m.rotation_euler = (0, 0, math.radians(-35))
        camera((.0, -.3, .075), (-.072, -.058, .016), 100, 11.0)
    else:                 # sitting on the comb base inside the box
        m.location = (-.012, -.016, .0298); m.rotation_euler = (0, 0, math.radians(200))
        camera((.06, -.17, .11), (-.01, -.012, .045), 65, 4.0)
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print('wrote', out)
