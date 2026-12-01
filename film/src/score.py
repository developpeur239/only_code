"""score.py - the one timeline the whole film obeys: which tooth sounds when, how the drum turns, what is broken.
No Blender here, so the picture (pins, teeth, tree lights) and the sound (music box, orchestra) read the same numbers.

Stille Nacht (Gruber, 1818), G major, 6/8. The comb has 18 teeth tuned to the G major scale from D4 to G6.
Three teeth are broken: E5, B5 and C6. Time is in seconds of film, 24 frames a second, 600 frames."""
import math

FPS, FRAMES = 24, 600
NAMES = ['D4', 'E4', 'F#4', 'G4', 'A4', 'B4', 'C5', 'D5', 'E5', 'F#5', 'G5', 'A5', 'B5', 'C6', 'D6', 'E6', 'F#6', 'G6']
MIDI = [62, 64, 66, 67, 69, 71, 72, 74, 76, 78, 79, 81, 83, 84, 86, 88, 90, 91]
T = {n: i for i, n in enumerate(NAMES)}
BROKEN = {T['E5']: 'needle', T['B5']: 'tinsel', T['C6']: 'frost'}   # tooth -> what will replace it

# the hand repairs: (tooth, real time the mouse plucks it)
REPAIRS = [(T['E5'], 13.8), (T['B5'], 15.5), (T['C6'], 17.2)]
REPAIRED_AT = {t: tm - .25 for t, tm in REPAIRS}                    # the item sits in the slot from this time

# shots: (name, first frame, last frame)
SHOTS = [('boite', 1, 96), ('trou', 97, 192), ('souris', 193, 300), ('reparations', 301, 432),
         ('cle', 433, 470), ('stille_nacht', 471, 600)]


def frame(t):
    return t * FPS + 1


# --- the melody, in score time (the drum's own clock) -----------------------------------------------------------
def _bar(kind, s0, d):
    e = d / 6.0     # one eighth note
    mel = {'silent': [('G5', 0, 1.5), ('A5', 1.5, .5), ('G5', 2, 1), ('E5', 3, 3)],
           'calm':   [('D6', 0, 2), ('D6', 2, 1), ('B5', 3, 3)],
           'bright': [('C6', 0, 2), ('C6', 2, 1), ('G5', 3, 3)]}[kind]
    acc = {'silent': [('G4', 0), ('D5', 3)], 'calm': [('D4', 0), ('A4', 3)], 'bright': [('G4', 0), ('D5', 3)]}[kind]
    ev = [dict(s=s0 + a * e, tooth=T[n], dur=b * e, voice='melody') for n, a, b in mel]
    ev += [dict(s=s0 + a * e, tooth=T[n], dur=3 * e, voice='bass') for n, a in acc]
    return ev


BARS = [('silent', 0.0, 2.0), ('silent', 2.0, 2.0), ('silent', 4.0, 2.0), ('silent', 6.0, 2.0),
        ('calm', 8.0, 2.0), ('bright', 10.0, 2.0),                      # the spring runs down inside this bar
        ('silent', 11.4, 1.8), ('calm', 13.2, 1.8), ('bright', 15.0, 1.8)]   # the finale, once the key is turned

# --- the drum's clock: score time s as a function of film time t -------------------------------------------------
SLOW0, SLOW_LEN = 9.4, 3.0          # the spring runs down: speed falls linearly to zero
S_STOP = SLOW0 + SLOW_LEN / 2       # where the drum stops (10.9)
KEY0, KEY1 = 18.0, 19.4             # the mouse turns the key; the drum starts again and reaches full speed at KEY1


def s_of_t(t):
    if t <= SLOW0:
        return t
    if t <= SLOW0 + SLOW_LEN:
        x = t - SLOW0
        return SLOW0 + x - x * x / (2 * SLOW_LEN)
    if t <= KEY1 - 1.0:
        return S_STOP
    if t <= KEY1:
        x = t - (KEY1 - 1.0)
        return S_STOP + x * x / 2
    return S_STOP + .5 + (t - KEY1)


def t_of_s(s):
    """first film time at which the drum reaches score time s (None if it never does)"""
    lo, hi = 0.0, FRAMES / FPS + 5
    if s_of_t(hi) < s:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        if s_of_t(mid) < s:
            lo = mid
        else:
            hi = mid
    return hi


S_END = 15.0 + 1.8
OMEGA = 2 * math.pi * .92 / S_END     # radians of drum per second of score: the whole tune fits in one turn
CONTACT = math.radians(42.5)          # where a pin meets a tooth tip, from the top of the drum towards the comb


def drum_angle(t):
    return OMEGA * s_of_t(t)


def pin_angle(s):
    """angle of a pin on the drum (in the drum's frame, from the top towards the comb at rest) for a note at score s"""
    return CONTACT + OMEGA * s


def events():
    """every pin, with the film time it strikes and what is heard: 'note', 'tk' (a pin passing a broken stub),
    or 'never' (the drum stopped before it got there)"""
    out = []
    for kind, s0, d in BARS:
        for ev in _bar(kind, s0, d):
            if S_STOP < ev['s'] < 11.4:      # the last beat of the dying bar: the arrangement leaves it empty
                continue
            t = t_of_s(ev['s'])
            ev['t'] = t
            if t is None or t > FRAMES / FPS:
                ev['heard'] = 'never'
            elif ev['tooth'] in BROKEN and t < REPAIRED_AT[ev['tooth']]:
                ev['heard'] = 'tk'
            else:
                ev['heard'] = 'note'
            # the drum slows: notes ring as long as the drum takes to reach the next beat
            if t is not None:
                t2 = t_of_s(ev['s'] + ev['dur'])
                ev['real_dur'] = (t2 - t) if t2 else 1.5
            out.append(ev)
    for tooth, t in REPAIRS:
        out.append(dict(s=None, t=t, tooth=tooth, dur=1.0, real_dur=1.2, voice='pluck', heard='note'))
    return sorted(out, key=lambda e: (e['t'] if e['t'] is not None else 1e9))


if __name__ == '__main__':
    for e in events():
        t = '%6.2f' % e['t'] if e['t'] is not None else '   -  '
        print(t, 'f%4d' % frame(e['t']) if e['t'] is not None else '  -  ', NAMES[e['tooth']].ljust(3), e['voice'].ljust(6), e['heard'])
