"""Arrange songs as MIDI, render with FluidSynth + FluidR3_GM, encode MP3.
Tunes: Twinkle Twinkle, Row Row Row Your Boat, Ode to Joy (public domain);
Bubbly Bop (original)."""
import random, subprocess, os, sys
from mido import MidiFile, MidiTrack, Message, MetaMessage, bpm2tempo

TPB = 480
SF2 = '/usr/share/sounds/sf2/FluidR3_GM.sf2'
OUT = '/home/claude/hatchling/music'
TMP = '/home/claude/music/tmp'
os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)
rnd = random.Random(7)

SEMI = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
def midi(n):
    acc = 1 if '#' in n else -1 if (len(n) > 2 and n[1] == 'b') else 0
    return 12 * (int(n[-1]) + 1) + SEMI[n[0]] + acc

def parse(mel, unit=1.0):
    """'C5 E5:2 -' -> [(start, dur, pitch|None)] in quarter-note beats; unit = beats per token."""
    out, t = [], 0.0
    for tok in mel.split():
        n, _, d = tok.partition(':')
        dur = (float(d) if d else 1.0) * unit
        out.append((t, dur, None if n == '-' else midi(n)))
        t += dur
    return out, t

CH = {'': [0, 4, 7], 'm': [0, 3, 7], '7': [0, 4, 7, 10], 'maj7': [0, 4, 7, 11], 'sus': [0, 5, 7]}
def chord(name, octave=3):
    root = name[0] + (name[1] if len(name) > 1 and name[1] in '#b' else '')
    q = name[len(root):]
    r = 12 * (octave + 1) + SEMI[root[0]] + (1 if '#' in root else -1 if 'b' in root else 0)
    return r, [r + i for i in CH[q]]

class Song:
    def __init__(self, bpm):
        self.ev = []; self.bpm = bpm
        self.ev.append((0, 0, MetaMessage('set_tempo', tempo=bpm2tempo(bpm))))
    def prog(self, ch, p, at=0.0):
        self.ev.append((int(at * TPB), 1, Message('program_change', channel=ch, program=p)))
    def cc(self, ch, n, v, at=0.0):
        self.ev.append((int(at * TPB), 1, Message('control_change', channel=ch, control=n, value=int(v))))
    def note(self, ch, t, d, p, v, tr=0, human=True):
        if p is None: return
        p += tr
        j = rnd.randint(-6, 6) if human and ch != 9 else 0
        v = max(1, min(127, int(v + (rnd.randint(-7, 7) if human else 0))))
        s = max(0, int(t * TPB) + j)
        e = max(s + 10, int((t + d) * TPB) - 8 + j)
        self.ev.append((s, 3, Message('note_on', channel=ch, note=p, velocity=v)))
        self.ev.append((e, 2, Message('note_off', channel=ch, note=p, velocity=0)))
    def melody(self, ch, notes, t0, v=90, tr=0, octv=0, legato=.95):
        for (t, d, p) in notes:
            if p is not None: self.note(ch, t0 + t, d * legato, p + 12 * octv, v, tr)
    def save(self, path):
        mf = MidiFile(ticks_per_beat=TPB); tk = MidiTrack(); mf.tracks.append(tk)
        last = 0
        for tick, _, msg in sorted(self.ev, key=lambda e: (e[0], e[1])):
            tk.append(msg.copy(time=tick - last)); last = tick
        tk.append(MetaMessage('end_of_track', time=TPB * 4))
        mf.save(path)

# ---------- accompaniment helpers (bar-based, 4/4 unless noted) ----------
def strum(s, ch, t, bar_beats, name, v=62, tr=0, pattern=(0, 1, 1.5, 2.5, 3, 3.5)):
    _, notes = chord(name, 4)
    vs = [1.0, .7, .8, .7, .9, .7]
    for i, b in enumerate(pattern):
        if b >= bar_beats: break
        for k, p in enumerate(notes if i % 2 == 0 else list(reversed(notes))):
            s.note(ch, t + b + k * .025, .45, p, v * vs[i % len(vs)], tr)
def arp(s, ch, t, beats, name, v=58, tr=0, step=.5, shape=(0, 7, 12, 16, 19, 16, 12, 7)):
    r, _ = chord(name, 3)
    third = 3 if 'm' in name[1:] and 'maj' not in name else 4
    shp = [x if x not in (16, 4) else x - 4 + third for x in shape]
    n = int(beats / step)
    for i in range(n):
        s.note(ch, t + i * step, step * 1.6, r + shp[i % len(shp)], v, tr)
def pad(s, ch, t, beats, name, v=46, tr=0):
    _, notes = chord(name, 4)
    for p in notes: s.note(ch, t, beats * .98, p, v, tr, human=False)
def bass(s, ch, t, beats, name, v=80, tr=0, step=2):
    r, _ = chord(name, 2)
    i = 0; b = 0.0
    while b < beats - 1e-6:
        s.note(ch, t + b, step * .85, r + (7 if i % 2 else 0) + 12, v, tr); b += step; i += 1
def drums(s, t, beats, kick=True, clap=True, shaker=True, v=1.0, six8=False):
    if six8:
        for i in range(6):
            if shaker: s.note(9, t + i * .5, .2, 70, (52 if i % 3 == 0 else 36) * v)
        if kick: s.note(9, t, .3, 36, 66 * v); s.note(9, t + 1.5, .3, 36, 50 * v)
        return
    for b in range(int(beats)):
        if kick and b % 2 == 0: s.note(9, t + b, .3, 36, 70 * v)
        if clap and b % 2 == 1: s.note(9, t + b, .3, 39, 46 * v)
    if shaker:
        for i in range(int(beats * 2)): s.note(9, t + i * .5, .2, 70, (46 if i % 2 == 0 else 32) * v)

def setup(s, chans):
    for ch, (prog, vol, rev, cho) in chans.items():
        if ch != 9: s.prog(ch, prog)
        s.cc(ch, 7, vol); s.cc(ch, 91, rev); s.cc(ch, 93, cho)

# ======================= BUBBLY BOP (original) =======================
def bubbly_bop():
    s = Song(116)
    A, la = parse('C5 E5 G5 E5 A5 G5 E5 - D5 E5 G5 A5 G5 - E5 - C5 E5 G5 C6 A5 G5 E5 D5 E5:4 C5:4 '
                  'A5 G5 E5 G5 A5 C6 A5 - G5 E5 D5 E5 G5:3 - E5 D5 C5 D5 E5 G5 A5 G5 C6:6 -:2', .5)
    B, lb = parse('A5:2 G5 E5 A5:2 C6:2 A5 G5 F5 E5 F5:4 E5:2 G5 E5 C5:2 E5 G5 D5 E5 D5 C5 D5:4 '
                  'A5:2 G5 E5 A5:2 C6:2 D6 C6 A5 G5 A5:4 G5 E5 G5 A5 G5 E5 D5 E5 C5:6 -:2', .5)
    cA = 'C G C C F C G C'.split(); cB = 'Am F C G Am F G C'.split()
    setup(s, {0: (12, 112, 40, 10), 1: (9, 78, 50, 10), 2: (24, 82, 45, 20), 3: (48, 58, 70, 30),
              4: (32, 100, 25, 0), 5: (45, 70, 45, 10), 9: (0, 92, 35, 0)})
    t = 0.0
    def section(mel, length, chords, lead, dbl=None, dbl_oct=0, strings=False, pizz=False, drum=1.0, clap=True, tr=0, lead_v=92):
        nonlocal t
        s.prog(0, lead, t)
        s.melody(0, mel, t, lead_v, tr)
        if dbl is not None: s.prog(1, dbl, t); s.melody(1, mel, t, 72, tr, octv=dbl_oct)
        for i, c in enumerate(chords):
            bt = t + i * 4
            (arp(s, 5, bt, 4, c, 60, tr, step=1, shape=(12, 16, 19, 16)) if pizz else strum(s, 2, bt, 4, c, 60, tr))
            bass(s, 4, bt, 4, c, 84, tr, step=2 if i % 2 == 0 else 1)
            if strings: pad(s, 3, bt, 4, c, 44, tr)
            if drum: drums(s, bt, 4, clap=clap, v=drum)
        t += length
    # intro
    for i, c in enumerate(['C', 'G']):
        strum(s, 2, t + i * 4, 4, c, 58); bass(s, 4, t + i * 4, 4, c, 80); drums(s, t + i * 4, 4, clap=False, v=.8)
    s.note(1, t + 7, .5, midi('G5'), 60); s.prog(1, 9)
    t += 8
    section(A, la, cA, 12)                                   # marimba
    section(A, la, cA, 9, dbl=12, dbl_oct=-1, strings=True)  # glock + marimba
    section(B, lb, cB, 73, strings=True, pizz=True, clap=False, lead_v=70)  # flute + pizz
    section(A, la, cA, 12, dbl=13, dbl_oct=0)                # marimba + xylophone
    section(B, lb, cB, 10, dbl=8, strings=True, drum=.7, clap=False)  # music box + celesta
    section(A, la, cA, 12, dbl=9, dbl_oct=0, strings=True)
    section(A, la, cA, 12, dbl=9, strings=True, tr=2, lead_v=96)  # key change up
    # outro: final chord
    for ch_, p in [(2, 24), (3, 48)]: pass
    strum(s, 2, t, 4, 'C', 64, 2, pattern=(0,)); pad(s, 3, t, 6, 'C', 50, 2); bass(s, 4, t, 4, 'C', 84, 2, step=4)
    s.note(0, t, 3, midi('C6'), 90, 2); s.note(1, t, 3, midi('C6'), 70, 2); s.note(9, t, 2, 49, 40)
    return s, t + 6

# ======================= TWINKLE =======================
def twinkle():
    s = Song(98)
    M, lm = parse('C5 C5 G5 G5 A5 A5 G5:2 F5 F5 E5 E5 D5 D5 C5:2 G5 G5 F5 F5 E5 E5 D5:2 G5 G5 F5 F5 E5 E5 D5:2 '
                  'C5 C5 G5 G5 A5 A5 G5:2 F5 F5 E5 E5 D5 D5 C5:2')
    ch = 'C C F C F C G C C G C G C G C G C C F C F C G C'.split()  # every 2 beats
    setup(s, {0: (10, 110, 60, 20), 1: (73, 66, 60, 20), 2: (46, 80, 60, 20), 3: (48, 54, 75, 30),
              4: (45, 86, 40, 0), 9: (0, 70, 40, 0)})
    t = 0.0
    arp(s, 2, t, 4, 'C', 54, step=.5); bass(s, 4, t, 4, 'C', 70, step=4); t += 4
    passes = [(10, None, False, 0, 0), (8, 73, True, .6, 0), (9, 12, True, .8, 0), (10, 8, True, .7, 2)]
    for lead, dbl, strings, drum, tr in passes:
        s.prog(0, lead, t); s.melody(0, M, t, 92 if lead != 9 else 100, tr)
        if dbl: s.prog(1, dbl, t); s.melody(1, M, t, 62, tr, octv=-1 if dbl in (73, 12) else 0)
        for i, c in enumerate(ch):
            bt = t + i * 2
            arp(s, 2, bt, 2, c, 52, tr, step=.5, shape=(0, 7, 12, 16))
            bass(s, 4, bt, 2, c, 74, tr, step=2)
            if strings: pad(s, 3, bt, 2, c, 40, tr)
            if drum:
                s.note(9, bt, .2, 70, 40 * drum); s.note(9, bt + 1, .2, 70, 30 * drum)
                if i % 2 == 0: s.note(9, bt, .3, 36, 52 * drum)
        t += lm
    # ending: harp sweep + held chord
    for k, p in enumerate([0, 4, 7, 12, 16, 19, 24, 28]):
        s.note(2, t + k * .12, 3, midi('C4') + p, 62, 2)
    pad(s, 3, t, 5, 'C', 46, 2); s.note(0, t + .5, 3, midi('C6'), 80, 2); bass(s, 4, t, 4, 'C', 70, 2, step=4)
    return s, t + 6

# ======================= ROW YOUR BOAT (a round, 6/8) =======================
def row():
    s = Song(138)  # quarter = 138 -> dotted quarter = 92
    M, lm = parse('C5:3 C5:3 C5:2 D5:1 E5:3 E5:2 D5:1 E5:2 F5:1 G5:6 C6 C6 C6 G5 G5 G5 E5 E5 E5 C5 C5 C5 '
                  'G5:2 F5:1 E5:2 D5:1 C5:6', .5)   # 8 bars of 3 beats = 24 beats
    BAR = 3.0
    setup(s, {0: (12, 112, 40, 10), 1: (73, 86, 55, 15), 2: (24, 76, 50, 20), 3: (9, 70, 55, 10),
              5: (71, 74, 50, 10), 4: (32, 92, 25, 0), 9: (0, 84, 35, 0)})
    voices = [(0, 2, 11, 92, 0), (1, 12, 10, 80, 0), (3, 22, 9, 70, 1), (5, 32, 8, 70, -1)]  # ch, start bar, cycles, vel, octave
    end_bar = 0
    for ch_, sb, cyc, v, o in voices:
        for k in range(cyc): s.melody(ch_, M, (sb + k * 8) * BAR, v, octv=o)
        end_bar = max(end_bar, sb + cyc * 8)
    for b in range(end_bar):
        t = b * BAR
        c = 'C' if b % 2 == 0 else ('C' if b % 4 == 1 else 'G')
        r, _ = chord('C', 3)
        for i, iv in enumerate([0, 7, 12, 16, 12, 7] if c == 'C' else [-5, 2, 7, 11, 7, 2]):
            s.note(2, t + i * .5, .9, r + iv, 54 if i else 62)
        bass(s, 4, t, 3, 'C' if c == 'C' else 'G', 80, step=1.5)
        if b >= 2: drums(s, t, 3, six8=True, v=.85 if b >= 12 else .6, kick=b >= 12)
    t = end_bar * BAR
    for i, p in enumerate([0, 7, 12, 16, 19, 24]): s.note(2, t + i * .1, 4, midi('C3') + p, 60)
    s.note(0, t, 3, midi('C5'), 80); s.note(1, t, 3, midi('E5'), 70); s.note(3, t, 3, midi('G5'), 60)
    bass(s, 4, t, 3, 'C', 80, step=3)
    return s, t + 5

# ======================= ODE TO JOY =======================
def ode():
    s = Song(108)
    A, la = parse('E5 E5 F5 G5 G5 F5 E5 D5 C5 C5 D5 E5 E5:1.5 D5:.5 D5:2')
    A2, la2 = parse('E5 E5 F5 G5 G5 F5 E5 D5 C5 C5 D5 E5 D5:1.5 C5:.5 C5:2')
    B, lb = parse('D5 D5 E5 C5 D5 E5:.5 F5:.5 E5 C5 D5 E5:.5 F5:.5 E5 D5 C5 D5 G4:2')
    cA = 'C C G G C C G G'.split(); cA2 = 'C C G G C C G C'.split(); cB = 'G C G C G G D7 G'.split()
    setup(s, {0: (0, 108, 45, 10), 1: (9, 74, 50, 10), 2: (0, 70, 45, 10), 3: (48, 60, 70, 30),
              4: (45, 96, 35, 0), 5: (73, 82, 55, 15), 9: (0, 82, 35, 0)})
    t = 0.0
    def part(mel, length, chords, lead, dbl=None, strings=False, drum=0.0, tr=0, piano_lh=True):
        nonlocal t
        s.prog(0, lead, t); s.melody(0, mel, t, 72 if lead == 73 else 92, tr)
        if dbl is not None: s.prog(1, dbl, t); s.melody(1, mel, t, 66, tr, octv=0 if dbl == 9 else -1)
        for i, c in enumerate(chords):
            bt = t + i * 2
            if piano_lh: arp(s, 2, bt, 2, c, 50, tr, step=.5, shape=(0, 7, 12, 7))
            bass(s, 4, bt, 2, c, 82, tr, step=1)
            if strings: pad(s, 3, bt, 2, c, 44, tr)
            if drum:
                s.note(9, bt, .3, 36, 64 * drum); s.note(9, bt + 1, .3, 39, 40 * drum)
                for k in range(4): s.note(9, bt + k * .5, .2, 42, (34 if k % 2 == 0 else 24) * drum)
        t += length
    for i, c in enumerate(['C', 'C', 'G', 'G']):
        arp(s, 2, t + i * 2, 2, c, 48, step=.5, shape=(0, 7, 12, 7)); pad(s, 3, t + i * 2, 2, c, 40)
    t += 8
    for lead, dbl, strings, drum, tr in [(0, None, False, 0, 0), (73, 9, True, .8, 0), (48, 9, True, 1.0, 2)]:
        part(A, la, cA, lead, dbl, strings, drum, tr)
        part(A2, la2, cA2, lead, dbl, strings, drum, tr)
        part(B, lb, cB, lead, dbl, strings, drum, tr)
        part(A2, la2, cA2, lead, dbl, strings, drum, tr)
    # tag
    pad(s, 3, t, 6, 'C', 52, 2); s.note(0, t, 4, midi('C5'), 86, 2); s.note(1, t, 4, midi('C6'), 66, 2)
    for i, p in enumerate([0, 4, 7, 12]): s.note(2, t + i * .1, 4, midi('C3') + p, 60, 2)
    bass(s, 4, t, 4, 'C', 80, 2, step=4); s.note(9, t, 2, 49, 36)
    return s, t + 6

# ======================= SOUND EFFECTS =======================
def sfx():
    out = {}
    s = Song(120); setup(s, {0: (9, 120, 50, 0)}); s.note(0, 0, .6, midi('B5'), 100, human=False); s.note(0, .22, 1.2, midi('E6'), 100, human=False); out['chime'] = (s, 2.2)
    s = Song(120); setup(s, {9: (0, 110, 20, 0)}); s.note(9, 0, .2, 76, 100, human=False); out['tick'] = (s, .6)
    s = Song(120); setup(s, {9: (0, 120, 25, 0)}); s.note(9, 0, .2, 75, 110, human=False); s.note(9, .12, .2, 37, 90, human=False); out['crack'] = (s, .7)
    s = Song(120); setup(s, {0: (47, 115, 40, 0)})
    for k in range(9): s.note(0, k * .1, .2, midi('C3') + (k % 2) * 7, 64 + k * 6, human=False)
    out['rumble'] = (s, 1.3)
    s = Song(150); setup(s, {0: (61, 104, 55, 10), 1: (9, 92, 60, 10), 2: (48, 80, 70, 20), 9: (0, 90, 40, 0)})
    for k, n in enumerate(['C5', 'E5', 'G5']): s.note(0, k * .5, .45, midi(n), 96, human=False); s.note(1, k * .5, .45, midi(n) + 12, 90, human=False)
    for p in [midi('C5'), midi('E5'), midi('G5'), midi('C6')]: s.note(0, 1.5, 2.2, p, 100, human=False)
    for p in [midi('C6'), midi('E6'), midi('G6'), midi('C7')]: s.note(1, 1.5 + (p % 5) * .04, 1.8, p, 90, human=False)
    for p in [midi('C4'), midi('G4'), midi('E5')]: s.note(2, 1.5, 2.5, p, 70, human=False)
    s.note(9, 1.5, 2, 57, 60, human=False)
    out['fanfare'] = (s, 5.0)
    s = Song(120); setup(s, {0: (46, 110, 55, 10)})
    for k, p in enumerate([0, 4, 7, 12, 16, 19, 24]): s.note(0, k * .07, 1.0, midi('C5') + p, 80, human=False)
    out['start'] = (s, 2.0)
    return out

def render(name, song, beats_or_secs, loud=-20, secs=False, br='112k'):
    mid = f'{TMP}/{name}.mid'; wav = f'{TMP}/{name}.wav'; mp3 = f'{OUT}/{name}.mp3'
    song.save(mid)
    subprocess.run(['fluidsynth', '-ni', '-q', '-g', '0.6', '-r', '44100', '-F', wav, SF2, mid], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    dur = beats_or_secs if secs else beats_or_secs * 60 / song.bpm
    af = f'atrim=0:{dur:.2f},afade=t=out:st={max(0, dur - (2.5 if not secs else .3)):.2f}:d={2.5 if not secs else .3},loudnorm=I={loud}:TP=-2:LRA=11'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', wav, '-af', af, '-ar', '44100', '-ac', '2', '-b:a', br, mp3], check=True)
    print(f'{name}: {dur:.1f}s  {os.path.getsize(mp3) / 1e6:.2f} MB')

if __name__ == '__main__':
    for name, fn in [('bubbly-bop', bubbly_bop), ('twinkle', twinkle), ('row-your-boat', row), ('ode-to-joy', ode)]:
        s, end = fn(); render(name, s, end)
    for name, (s, secs) in sfx().items():
        render('sfx-' + name, s, secs, loud=-18, secs=True, br='96k')
