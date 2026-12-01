"""music.py - the sound of the film, from score.py: the music box (synthesised tines), the mechanism (governor whirr,
the spring dying, the ratchet of the key), the wind outside, and the strings and harp of VSCO 2 Community Edition (CC0
samples, fetched by a script into a folder outside the repository, never committed).

  python music.py OUT.wav VSCO_DIR
"""
import sys, os, math, wave, glob, re
import numpy as np
import score

SR = 48000
DUR = score.FRAMES / score.FPS
N = int(SR * DUR)
rng = np.random.default_rng(1)


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


# ------------------------------------------------------------------ filters and helpers
def onepole_lp(x, fc):
    a = math.exp(-2 * math.pi * fc / SR); y = np.empty_like(x); s = 0.0
    for i in range(len(x)):
        s = (1 - a) * x[i] + a * s; y[i] = s
    return y


def biquad_bp(x, fc, q):
    w = 2 * math.pi * fc / SR; al = math.sin(w) / (2 * q)
    b0, b1, b2, a0, a1, a2 = al, 0, -al, 1 + al, -2 * math.cos(w), 1 - al
    return lfilter([b0 / a0, b1 / a0, b2 / a0], [1, a1 / a0, a2 / a0], x)


def lfilter(b, a, x):
    y = np.zeros_like(x); x1 = x2 = y1 = y2 = 0.0
    b0, b1, b2 = b; _, a1, a2 = a
    for i in range(len(x)):
        v = b0 * x[i] + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, x[i], y1, v; y[i] = v
    return y


def fftconv(x, h):
    n = 1 << int(math.ceil(math.log2(len(x) + len(h))))
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(h, n), n)[:len(x)]


def reverb_ir(t60, seed, pre=.012, bright=6000):
    r = np.random.default_rng(seed); n = int(SR * t60 * 1.2)
    t = np.arange(n) / SR
    ir = r.standard_normal(n) * np.exp(-6.9 * t / t60)
    # darker as it decays
    ir = np.concatenate([np.zeros(int(pre * SR)), ir])
    spec = np.fft.rfft(ir); f = np.fft.rfftfreq(len(ir), 1 / SR)
    spec /= np.sqrt(1 + (f / bright) ** 2)
    ir = np.fft.irfft(spec, len(ir))
    return ir / np.sqrt((ir ** 2).sum())


def place(buf, sig, t, pan=0.0, gain=1.0):
    i = int(round(t * SR))
    if i >= buf.shape[1] or i + len(sig) <= 0:
        return
    j0 = max(0, -i); sig = sig[j0:]; i = max(0, i)
    n = min(len(sig), buf.shape[1] - i)
    l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    buf[0, i:i + n] += sig[:n] * gain * l * 1.414
    buf[1, i:i + n] += sig[:n] * gain * r * 1.414


# ------------------------------------------------------------------ the music box
TRANSPOSE = 12          # a comb sings an octave above the written notes
MODES = [(1.0, 1.0, 1.0), (5.93, .18, .22), (17.0, .05, .07), (2.003, .03, .5)]   # ratio, amp, decay factor


def tine(midi, dur, vel=1.0):
    """a plucked steel tine: a cantilever's modes (the upper ones die fast), a lead-weighted fundamental, a click"""
    f0 = hz(midi + TRANSPOSE); L = int(SR * min(4.0, dur + 2.5)); t = np.arange(L) / SR
    tau = 2.2 * (1000 / f0) ** .6
    x = np.zeros(L)
    for k, (r, a, d) in enumerate(MODES):
        f = f0 * r
        if f > SR * .45:
            continue
        ph = rng.uniform(0, 2 * math.pi)
        beat = 1 + .0004 * math.sin(k + midi)       # two slightly mistuned halves of the tooth beat gently
        x += a * np.exp(-t / (tau * d)) * (np.sin(2 * math.pi * f * t + ph) + .3 * np.sin(2 * math.pi * f * beat * t + ph))
    # the pin's release: a click and a sliver of noise
    c = int(.004 * SR); cl = rng.standard_normal(c) * np.exp(-np.arange(c) / (.0007 * SR))
    x[:c] += .25 * np.diff(np.concatenate([[0], cl]))
    # damper: a note that is cut short (the drum slowed into silence) dies faster
    x *= np.minimum(1.0, np.exp(-(t - dur - 1.2).clip(0) / .25))
    return x * vel


def tk():
    """a pin flicking past a broken stub: a dry metal tick"""
    L = int(.05 * SR); t = np.arange(L) / SR
    x = rng.standard_normal(L) * np.exp(-t / .0012)
    x = biquad_bp(x, 5200, 2.5) * 2.0
    x += .35 * np.sin(2 * math.pi * 2950 * t) * np.exp(-t / .012)
    return x


def body_ir():
    """the wooden case: a few low resonances and a short ring"""
    L = int(.09 * SR); t = np.arange(L) / SR; ir = np.zeros(L); ir[0] = 1.0
    for f, a, d in ((310, .5, .012), (620, .35, .009), (1180, .25, .006), (2400, .12, .004)):
        ir += a * np.sin(2 * math.pi * f * t) * np.exp(-t / d) * .05
    return ir


def music_box(buf):
    box = np.zeros((2, N))
    for ev in score.events():
        if ev['t'] is None or ev['heard'] == 'never':
            continue
        pan = -.35 + .7 * ev['tooth'] / 17
        if ev['heard'] == 'tk':
            place(box, tk(), ev['t'], pan, .22)
            continue
        vel = {'melody': 1.0, 'bass': .55, 'pluck': .8}[ev['voice']]
        place(box, tine(score.MIDI[ev['tooth']], ev['real_dur'], vel), ev['t'], pan, .16)
    h = body_ir()
    for c in range(2):
        box[c] = fftconv(box[c], h)
    buf += box
    return box


# ------------------------------------------------------------------ the mechanism, the key, the wind
def drum_speed(t):
    return (score.s_of_t(t + .01) - score.s_of_t(t)) / .01


def mechanism(buf):
    t = np.arange(N) / SR
    v = np.array([drum_speed(x) for x in t[::480]]); v = np.interp(t, t[::480], v)
    whirr = biquad_bp(rng.standard_normal(N), 1400, 1.2) * (.5 + .5 * np.sin(2 * math.pi * 38 * v * t))
    place(buf, onepole_lp(whirr, 2500) * v * .006, 0, .1)
    # the spring gives out: a soft clack when the drum stops
    stop = score.SLOW0 + score.SLOW_LEN
    L = int(.15 * SR); tt = np.arange(L) / SR
    clack = rng.standard_normal(L) * np.exp(-tt / .004) * .5 + np.sin(2 * math.pi * 180 * tt) * np.exp(-tt / .03)
    place(buf, onepole_lp(clack, 3000), stop, .1, .12)
    # the key: a ratchet click every few degrees while it turns (two pushes, see film.py)
    k0, k1 = score.KEY0, score.KEY1 - .4
    for push0, push1 in ((k0 + .17, (k0 + k1) / 2), ((k0 + k1) / 2 + .2, k1)):
        n = 9
        for i in range(n):
            tc = push0 + (push1 - push0) * (i / n) ** .8
            L = int(.03 * SR); tt = np.arange(L) / SR
            c = biquad_bp(rng.standard_normal(L) * np.exp(-tt / .0015), 3600, 3) * 1.5 + .3 * np.sin(2 * math.pi * 1700 * tt) * np.exp(-tt / .006)
            place(buf, c, tc, .45, .16)


def wind(buf):
    t = np.arange(N) / SR
    g = .5 + .5 * np.sin(2 * math.pi * .07 * t + 1) * np.sin(2 * math.pi * .031 * t)
    # the room is quieter than the night: more of it in the silence after the spring dies
    stop = score.SLOW0 + score.SLOW_LEN
    g *= 1 + 1.2 * np.exp(-((t - stop - 1.0) / 1.2) ** 2)
    for c in range(2):
        x = onepole_lp(onepole_lp(rng.standard_normal(N), 380), 900)
        buf[c] += x * g * .05


# ------------------------------------------------------------------ the orchestra (VSCO 2 CE, CC0)
def read_wav(p):
    with wave.open(p) as w:
        sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if sw == 3:
        a = np.frombuffer(raw, np.uint8).reshape(-1, 3)
        x = (a[:, 0].astype(np.int32) | (a[:, 1].astype(np.int32) << 8) | (a[:, 2].astype(np.int32) << 16))
        x = np.where(x >= 1 << 23, x - (1 << 24), x) / float(1 << 23)
    elif sw == 2:
        x = np.frombuffer(raw, np.int16) / 32768.0
    else:
        x = np.frombuffer(raw, np.int32) / 2.0 ** 31
    x = x.reshape(-1, ch).mean(1)
    if sr != SR:
        x = np.interp(np.arange(0, len(x) * SR / sr) * sr / SR, np.arange(len(x)), x)
    return x


def f0_of(x):
    """the pitch of a sustained sample, by autocorrelation on its steady middle (file names disagree on octaves)"""
    a = len(x) // 4; seg = x[a:a + 8192] * np.hanning(8192)
    r = np.fft.irfft(np.abs(np.fft.rfft(seg, 16384)) ** 2)[:SR // 30]
    lo = SR // 2000; k = lo + int(np.argmax(r[lo:]))
    # prefer the shortest period that is nearly as strong (avoid octave errors downward)
    for d in (2, 3):
        kk = int(round(k / d))
        if kk > lo and r[kk] > .85 * r[k]:
            k = kk
    return SR / k


class Bank:
    def __init__(self, files):
        self.s = []
        for p in files:
            x = read_wav(p)
            if len(x) < SR // 2:
                continue
            m = 69 + 12 * math.log2(f0_of(x) / 440.0)
            self.s.append((m, x / (np.abs(x).max() + 1e-9)))
        self.s.sort(key=lambda q: q[0])

    def note(self, midi, dur, attack=.35, release=.8):
        m0, x = min(self.s, key=lambda q: abs(q[0] - midi))
        r = 2 ** ((midi - m0) / 12)
        L = int(min(len(x) / r, SR * (dur + release)))
        y = np.interp(np.arange(L) * r, np.arange(len(x)), x)
        t = np.arange(L) / SR
        env = np.minimum(1, t / attack) * np.where(t < dur, 1.0, np.exp(-(t - dur) / (release / 3)))
        return y * env


def pick(d, pat, soft=True):
    fs = sorted(glob.glob(os.path.join(d, pat)))
    v1 = [f for f in fs if re.search(r'_v1', f)]
    return v1 if soft and v1 else fs


def orchestra(buf, vsco):
    S = os.path.join(vsco, 'Strings')
    vln = Bank(pick(os.path.join(S, 'Violin Section', 'susVib'), '*.wav'))
    vla = Bank(pick(os.path.join(S, 'Viola Section', 'susvib'), '*.wav'))
    vcl = Bank(pick(os.path.join(S, 'Cello Section', 'susvib'), '*.wav'))
    harp = Bank(sorted(glob.glob(os.path.join(S, 'Harp', '*.wav'))))
    orch = np.zeros((2, N))
    G, D, C = 'G', 'D', 'C'
    chords = {'G': [(vcl, 43), (vla, 50), (vla, 59), (vln, 67)], 'D': [(vcl, 50), (vla, 57), (vln, 66), (vln, 74)],
              'C': [(vcl, 48), (vla, 55), (vla, 64), (vln, 67)]}
    # the strings come in under the second repair, warm up under the third, hush for the key, then carry the finale
    plan = [(15.3, 1.7, G, .35, .9), (17.0, 1.1, C, .45, .5), (18.1, 1.4, G, .3, .6),
            (19.4, 1.8, G, .8, .3), (21.2, 1.8, D, .85, .3), (23.0, 2.0, G, .9, .3)]
    for t0, dur, ch, g, att in plan:
        for k, (bank, m) in enumerate(chords[ch]):
            place(orch, bank.note(m, dur, attack=att, release=1.0), t0, -.4 + .8 * k / 3, g * .11)
    # harp: a rolled chord at each finale downbeat, and a last high G
    for t0, ch in ((19.4, [43, 50, 55, 59, 62]), (21.2, [38, 45, 50, 54, 57]), (23.0, [43, 50, 55, 59, 67, 71])):
        for k, m in enumerate(ch):
            place(orch, harp.note(m, 2.5, attack=.003, release=1.5), t0 + .045 * k, -.2 + .1 * k, .09)
    # the end: everything fades with the last note
    t = np.arange(N) / SR
    orch *= np.where(t > 24.0, np.cos(np.clip((t - 24.0) / 1.0, 0, 1) * math.pi / 2), 1.0)
    buf += orch
    return orch


def write_wav(p, x):
    x = np.clip(x, -1, 1)
    with wave.open(p, 'w') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x.T * 32767).astype(np.int16).tobytes())


if __name__ == '__main__':
    out, vsco = sys.argv[1], sys.argv[2]
    dry = np.zeros((2, N))
    box = music_box(dry)
    mechanism(dry)
    orch = orchestra(dry, vsco)
    wind(dry)
    # one room for everything; the orchestra a little further away than the box
    wet = np.zeros_like(dry)
    for c in range(2):
        wet[c] = fftconv(dry[c] + orch[c] * .8, reverb_ir(1.6, 10 + c))
    mix = dry + wet * .22
    t = np.arange(N) / SR
    mix *= np.minimum(1, t / .3)                                 # a soft start
    mix *= np.where(t > DUR - .25, (DUR - t) / .25, 1.0).clip(0, 1)
    mix *= .89 / np.abs(mix).max()
    write_wav(out, mix)
    print('wrote', out, '%.1f s' % DUR)
