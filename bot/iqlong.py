"""Professor Owl weekly long IQ test (16:9, 1920x1080): intro -> 4 levels (easy, medium, hard, genius) -> 15 famous brain tests
with a 10 s timer each -> score table. Reuses the game bank (iqgames) and drawing kit (iqkit): every game screen is the portrait
game panel, scaled into the right side of the frame; the owl, timer, progress and captions sit on the left."""
import json, math, os, random, subprocess, sys
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from iqkit import *
import iqgames as G
import iqshow as S
import iqsnd as snd

LW, LH = 1920, 1080
VOICE = S.VOICE; VSR = S.VSR; SR = snd.SR
TMR = 15.0; MEM = 4.0
PS = 0.86; PX = 830; PY = 34 - 185 * PS          # portrait game panel -> landscape
LEVELS = [('EASY', GREEN, "Level one. Easy. Let's warm up your brain!"),
          ('MEDIUM', BLUE, 'Score check! How many so far? Level two. Medium. Now it gets harder.'),
          ('HARD', PURP, 'Score check! Level three. Hard. Only sharp brains get these.'),
          ('GENIUS', RED, 'Score check! Final level. Genius. Most people fail here!')]
PLAN = [['lines', 'circles', 'clock', 'sequence'], ['scales', 'memory', 'sequence', 'squares3'],
        ['matrix', 'rotation', 'crt', 'sequence'], ['crt', 'squares4', 'rotation']]
FACTS = {'lines': "Even when you know the trick, your eyes still see it. That's why it is so famous.",
         'circles': 'Scientists found that some people, who grew up far from cities, are fooled much less by this one.',
         'scales': 'Puzzles like this are used in real IQ tests. They are called figure weights.',
         'rotation': 'In nineteen seventy one, scientists showed we really turn shapes in our heads. Bigger turns take longer.',
         'crt': 'This comes from the Cognitive Reflection Test. Even many top university students get it wrong.',
         'memory': 'Seven, plus or minus two. This is called Miller\'s law, from nineteen fifty six.',
         'sequence': 'Number patterns are one of the oldest parts of IQ tests.',
         'matrix': 'Puzzles like this come from Raven\'s Matrices, first made in the nineteen thirties.',
         'squares': 'Most people only count the small squares, and stop too early.',
         'clock': 'Tip: add the hours first, then the minutes, and you will never get lost.'}
NUMS = ['one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen']

def _game(rng, kind, used):
    for _ in range(300):
        if kind.startswith('squares'):
            g = G.gen_squares(rng)
            if g['n'] != int(kind[-1]): continue
        else: g = G.GENS[kind](rng)
        key = (g['type'], g.get('kind'), g['explain'])
        if key in used or (g['type'] == 'crt' and any(u[0] == 'crt' and u[1] == g.get('kind') for u in used)): continue
        used.add(key); return g
    raise RuntimeError(f'no fresh {kind}')

def new_long(n, seed):
    rng = random.Random(seed); used = set(); levels = []
    for plan in PLAN:
        p = plan[:]; rng.shuffle(p); levels.append([_game(rng, k, used) for k in p])
    lines = ["Welcome to Professor Owl's big IQ test! Fifteen famous brain tests, from easy to genius.",
             'Grab a pen and keep your score. You get fifteen seconds for each one. Ready? Let\'s go!']
    k = 0
    for L, games in enumerate(levels):
        levels_li = len(lines); lines.append(LEVELS[L][2])
        for g in games:
            k += 1; g['k'] = k; g['level_name'] = LEVELS[L][0]
            g['li'] = {'intro': len(lines)}; lines.append(f'Number {NUMS[k - 1]}. ' + g['intro'])
            if g.get('q2'): g['li']['q2'] = len(lines); lines.append(g['q2'])
            g['li']['explain'] = len(lines); lines.append(g['explain'])
            g['li']['fact'] = len(lines); lines.append(FACTS[g['type']])
        games[0]['level_li'] = levels_li
    lines.append("That's all fifteen! Count your score. Fourteen or fifteen, genius brain. Ten to thirteen, sharp brain. "
                 'Six to nine, good brain. Under six, sleepy brain.')
    lines.append('Comment your score below, and subscribe for a new test every day!')
    title = f'The Big IQ Test: 15 Famous Brain Tests, Easy to Genius 🦉 #{n}'
    desc = (f"Professor Owl's Big IQ Test #{n}: 15 famous brain tests in 4 levels, from easy to genius. Optical illusions, balance scales, "
            'mental rotation, memory, number sequences, Raven-style matrices and the famous trick questions most people get wrong.\n'
            'You get 15 seconds for each one. Keep your score and comment it below!\n\n#iqtest #braintest #puzzle #brainteaser #quiz')
    tags = ['iq test', 'brain test', 'puzzle', 'brain teaser', 'riddles', 'optical illusion', 'quiz', 'professor owl', 'test your brain', 'iq quiz']
    return dict(n=n, seed=seed, levels=levels, lines=lines, title=title, description=desc, tags=tags)

def synth(ep, vo_dir):
    import voice
    os.makedirs(vo_dir, exist_ok=True)
    for i, t in enumerate(ep['lines']):
        p = os.path.join(vo_dir, f'{i:02d}.wav')
        if os.path.exists(p): continue
        sf.write(p, voice._say(t, 0.96 if i < 2 else 0.94, VOICE).astype(np.float32), VSR, subtype='PCM_16')

# ------------------------------------------------------------------ landscape pieces
def lbg(c, tt, pal, rays=False, rx=LW / 2, ry=LH / 2):
    a, b = pal; g = cairo.LinearGradient(0, 0, 0, LH); g.add_color_stop_rgb(0, *hx(a)); g.add_color_stop_rgb(1, *hx(b)); c.set_source(g); c.paint()
    if rays:
        c.save(); c.translate(rx, ry); c.rotate(tt * 0.2)
        for q in range(18): c.move_to(0, 0); c.arc(0, 0, 2400, q / 18 * TAU, (q + 0.5) / 18 * TAU); c.close_path(); c.set_source_rgba(1, 1, 1, 0.26); c.fill()
        c.restore()
    off = (tt * 18) % 90
    for y in range(-90, LH + 90, 90):
        for x in range(0, LW + 90, 90): c.new_path(); c.arc(x + ((y // 90) % 2) * 45, y + off, 5, 0, TAU); c.set_source_rgba(1, 1, 1, 0.3); c.fill()
    for q in range(14):
        r_ = random.Random(q * 7 + 1); x = r_.uniform(40, LW - 40); sp = r_.uniform(20, 45); y = (r_.uniform(0, LH + 200) - tt * sp) % (LH + 200) - 100
        c.save(); c.translate(x + 18 * math.sin(tt * 0.8 + q), y); c.rotate(0.3 * math.sin(tt * 0.6 + q))
        txt(c, '?+★'[q % 3], 0, 0, r_.uniform(50, 90), (1, 1, 1), a=0.45); c.restore()

def lcaptions(c, tt, groups, x, y, maxw, size=76):
    for g in groups:
        if g[0][1] <= tt < g[-1][2] + 0.05:
            sc = 0.86 + 0.14 * ease(min(1, (tt - g[0][1]) / 0.12))
            c.save(); c.translate(x, y); c.select_font_face('Anton'); c.set_font_size(size)
            ws = [w.upper() for w, _, _ in g]; sp = size * 0.27; widths = [c.text_extents(w)[4] for w in ws]; tot = sum(widths) + sp * (len(ws) - 1)
            k = min(1.0, maxw / max(1, tot)); c.scale(sc * k, sc * k); xx = -tot / 2
            for (w, s0, e0), ww, wd in zip(g, ws, widths):
                txt(c, ww, xx, 0, size, GOLD if s0 <= tt < e0 + 0.05 else (1, 1, 1), stroke=INK, sw=size * 0.18, face='Anton', anchor='l'); xx += wd + sp
            c.restore(); return

def chip(c, s, x, y, size, bg, on=True, k=1.0):
    if k <= 0.01: return
    c.save(); c.translate(x, y); sc = back(min(1, k)); c.scale(sc, sc)
    c.select_font_face('Inter Black'); c.set_font_size(size); tw = c.text_extents(s)[2]; pw, ph = tw + size * 1.1, size * 1.7
    rr_(c, -pw / 2, -ph / 2, pw, ph, ph / 2); fs(c, bg if on else (0.93, 0.93, 0.95), 6, 1.0 if on else 0.6)
    txt(c, s, 0, 0, size, (1, 1, 1) if on else INK, a=1.0 if on else 0.5); c.restore()

class Long:
    def __init__(self, ep, vo_dir):
        self.ep = ep; self.AUD = [sf.read(os.path.join(vo_dir, f'{i:02d}.wav'))[0].astype(np.float32) for i in range(len(ep['lines']))]
        D = [len(a) / VSR for a in self.AUD]; self.EV = {}; t = 0.3
        def say(i, gap):
            nonlocal t; self.EV[i] = (t, t + D[i]); t += D[i] + gap
        def wait(d):
            nonlocal t; a = t; t += d; return (a, a + d)
        self.SEGS = [('intro', 0.0, None)]
        say(0, 0.35); say(1, 0.6)
        self.TL = []; self.games = []
        for L, games in enumerate(self.ep['levels']):
            self.SEGS.append(('level', t - 0.1, L)); say(games[0]['level_li'], 0.7)
            for g in games:
                tl = {'g0': t - 0.1}; self.SEGS.append(('game', t - 0.1, len(self.games)))
                say(g['li']['intro'], 0.15); tl['intro'] = self.EV[g['li']['intro']]
                if 'q2' in g['li']: tl['mem'] = wait(MEM); t += 0.1; say(g['li']['q2'], 0.15); tl['q2'] = self.EV[g['li']['q2']]
                tl['tm'] = wait(TMR); t += 0.2; say(g['li']['explain'], 0.3); tl['explain'] = self.EV[g['li']['explain']]
                say(g['li']['fact'], 0.8); tl['fact'] = self.EV[g['li']['fact']]
                self.TL.append(tl); self.games.append(g)
        self.SEGS.append(('end', t - 0.1, None)); self.END = t - 0.1
        say(len(ep['lines']) - 2, 0.5); say(len(ep['lines']) - 1, 1.0)
        self.TOTAL = round(t + 0.6, 2); self.NF = int(self.TOTAL * FPS)
        self.CAPS = []
        for i, s in enumerate(ep['lines']):
            ws = s.split(); a, b = self.EV[i]; tot = sum(len(w) + 2 for w in ws); x = a; timed = []
            for w in ws: d = (b - a) * (len(w) + 2) / tot; timed.append((w, x, x + d)); x += d
            grp = []
            for w in timed:
                grp.append(w)
                if len(grp) == 3 or w[0][-1] in '.,!?:': self.CAPS.append(grp); grp = []
            if grp: self.CAPS.append(grp)
        self.burst_at = {}

    def talk(self, tt):
        for i, (a, b) in self.EV.items():
            if a <= tt < b:
                k = int((tt - a) * VSR); s_ = self.AUD[i][max(0, k - 600):k + 600]
                return min(1.0, float(np.sqrt(np.mean(s_ ** 2))) * 9) if len(s_) else 0.0
        return 0.0

    def seg_at(self, tt):
        i = max(k for k in range(len(self.SEGS)) if self.SEGS[k][1] <= tt); return i, self.SEGS[i]

    # ---------------------------------------------------------- screens
    def intro(self, c, tt):
        lbg(c, tt, BGS[0], rays=True, rx=560, ry=560)
        owl(c, tt, 560, 560, 1.15, 'happy', 'wave', (0.3, 0), hop=0.4 * math.exp(-tt * 5), talk=self.talk(tt))
        stamp(c, 'THE BIG', 1380, 200, 120, INK, seg(tt, 0.2, 0.35), -0.04)
        stamp(c, 'IQ TEST', 1380, 370, 230, RED, seg(tt, 0.6, 0.75), -0.04)
        pill(c, '15 FAMOUS BRAIN TESTS', 1380, 560, 56, SKY, k=seg(tt, 1.2, 1.5))
        for q, (name, col, _) in enumerate(LEVELS):
            chip(c, name, 1060 + q * 215, 700, 40, col, k=seg(tt, 1.8 + q * 0.2, 2.1 + q * 0.2))
            if q < 3: txt(c, '›', 1167 + q * 215, 700, 60, INK, a=seg(tt, 2.0 + q * 0.2, 2.2 + q * 0.2))
        pill(c, '15 SECONDS EACH · KEEP YOUR SCORE', 1380, 840, 40, PINK, k=seg(tt, self.EV[1][0], self.EV[1][0] + 0.3))
        lcaptions(c, tt, self.CAPS, LW / 2, 990, 1500, 80)

    def level(self, c, tt, L, t0):
        name, col, _ = LEVELS[L]; u = tt - t0
        lbg(c, tt, BGS[1 + L], rays=True, rx=1250, ry=430)
        owl(c, tt, 470, 560, 1.05, 'shock' if L == 3 else 'proud', 'cheer' if L < 3 else 'shock', hop=0.5 * math.exp(-u * 5), talk=self.talk(tt))
        if L: pill(c, 'SCORE CHECK!', 1250, 120, 46, YEL, fg=INK, k=seg(u, 0.1, 0.4))
        stamp(c, f'LEVEL {L + 1}', 1250, 290, 170, INK, seg(u, 0.2, 0.35), -0.04)
        stamp(c, name, 1250, 490, 210, col, seg(u, 0.6, 0.75), -0.04)
        for q, (nm, cl, _) in enumerate(LEVELS):
            chip(c, nm, 935 + q * 210, 690, 38, cl, on=q <= L, k=seg(u, 1.0 + q * 0.1, 1.3 + q * 0.1))
        lcaptions(c, tt, self.CAPS, LW / 2, 990, 1500, 80)

    def game(self, c, tt, gi, t0):
        g = self.games[gi]; tl = self.TL[gi]; L = [x[0] for x in LEVELS].index(g['level_name'])
        lbg(c, tt, BGS[1 + (gi % 5)])
        u = tt - t0; slide = 1 - eout(min(1, u / 0.4))
        rv = tl['tm'][1]; zoom = 1 + 0.03 * math.sin(math.pi * seg(tt, rv, rv + 0.35))
        c.save(); c.translate(PX + slide * 1200, PY); c.scale(PS * zoom, PS * zoom)
        game_title(c, tt, tl['g0'], g['k'], g['title'])
        p = G.DRAW[g['type']](c, tt, g, tl)
        if p: burst(c, tt, rv, *p)
        c.restore()
        # left column: level, progress, owl, timer
        chip(c, f'LEVEL {L + 1} · {LEVELS[L][0]}', 370, 64, 36, LEVELS[L][1])
        for q in range(15):
            x = 370 + (q - 7) * 40; done = q < gi or (q == gi and tt > rv); cur = q == gi
            c.new_path(); c.arc(x, 140, 15 if cur else 11, 0, TAU)
            fs(c, LEVELS[min(3, q // 4)][1] if done else ((1, 1, 1) if cur else (0.9, 0.9, 0.93)), 5)
        txt(c, f'QUESTION {g["k"]} OF 15', 370, 196, 36, INK)
        tm = tl['tm']; thinking = tm[0] <= tt < tm[1]; cheer = 0 <= tt - tm[1] < 1.3
        hop = math.sin(math.pi * seg(tt, tm[1], tm[1] + 0.45)) + 0.5 * math.sin(math.pi * seg(tt, tm[1] + 0.45, tm[1] + 0.8))
        owl(c, tt, 370, 470, 0.8, 'think' if thinking else ('proud' if cheer else 'happy'), 'think' if thinking else ('cheer' if cheer else 'point'),
            (0.5, -0.5) if thinking else (0.8, -0.2), hop=hop * 0.6, tilt=0.08 * math.sin(tt * 3) if thinking else 0.0, talk=self.talk(tt))
        timer(c, 370, 850, tt, tm)
        if tm[0] - 0.2 < tt < tm[1] + 0.4: txt(c, 'PAUSE IF YOU NEED MORE TIME', 370, 990, 30, INK, a=0.55 * seg(tt, tm[0], tm[0] + 0.4) * (1 - seg(tt, tm[1], tm[1] + 0.3)))
        lcaptions(c, tt, self.CAPS, 370, 990, 680, 70)

    def end(self, c, tt):
        u = tt - self.END
        lbg(c, tt, BGS[6], rays=True, rx=470, ry=560)
        owl(c, tt, 470, 560, 1.0, 'proud', 'cheer', hop=abs(math.sin(u * 4.5)) * 0.5, talk=self.talk(tt))
        txt(c, 'WHAT IS YOUR SCORE?', 1290, 110, 96, INK, stroke=(1, 1, 1), sw=16, a=seg(u, 0.1, 0.4))
        rows = (('14-15', 'GENIUS BRAIN', RED), ('10-13', 'SHARP BRAIN', PURP), ('6-9', 'GOOD BRAIN', BLUE), ('0-5', 'SLEEPY BRAIN', YEL))
        for k, (sc_, lab, col) in enumerate(rows):
            a = seg(u, 0.4 + k * 0.15, 0.7 + k * 0.15)
            if a <= 0: continue
            c.save(); c.translate(1290, 280 + k * 150); c.scale(back(a), back(a))
            rr_(c, -400, -60, 800, 120, 34); fs(c, (1, 1, 1), 8); c.new_path(); rr_(c, -390, -50, 230, 100, 28); fs(c, col, 6)
            txt(c, sc_, -275, 3, 56, (1, 1, 1)); txt(c, lab, 110, 3, 54, INK); c.restore()
        pill(c, 'SUBSCRIBE · NEW TEST EVERY DAY', 1290, 900, 44, RED, k=seg(tt, self.EV[len(self.ep['lines']) - 1][0], self.EV[len(self.ep['lines']) - 1][0] + 0.3))
        lcaptions(c, tt, self.CAPS, LW / 2, 1010, 1500, 70)

    def frame(self, c, f):
        tt = f / FPS; i, (kind, t0, d) = self.seg_at(tt)
        if kind == 'intro': self.intro(c, tt)
        elif kind == 'level': self.level(c, tt, d, t0)
        elif kind == 'game': self.game(c, tt, d, t0)
        else: self.end(c, tt)
        if i > 0 and tt - t0 < 0.25:     # quick white flash between screens
            c.set_source_rgba(1, 1, 1, 0.55 * (1 - (tt - t0) / 0.25)); c.paint()
        if tt > self.TOTAL - 0.5: c.set_source_rgba(0, 0, 0, seg(tt, self.TOTAL - 0.5, self.TOTAL)); c.paint()

    def audio(self, path):
        n = int(self.TOTAL * SR); mx = snd.Mixer(self.TOTAL); vo = np.zeros(n, np.float32)
        for i, (a, b) in self.EV.items():
            x = self.AUD[i]; up = np.interp(np.arange(int(len(x) * SR / VSR)) * VSR / SR, np.arange(len(x)), x).astype(np.float32)
            s0 = int(a * SR); vo[s0:s0 + len(up)] += up[:n - s0]
        vo = S.hpf(vo, 90); vo = vo + 0.35 * S.bpf(vo, 2200, 5000); vo = np.tanh(vo * 2.2) / np.tanh(2.2); vo = vo / (np.max(np.abs(vo)) + 1e-9) * 0.9
        bed = S.serious_bed(n, self.TOTAL)
        duck = np.convolve((np.abs(vo) > 0.02).astype(np.float32), np.ones(6000) / 6000, 'same'); bed *= 1 - 0.7 * np.clip(duck * 3, 0, 1)
        bed = bed / (np.max(np.abs(bed)) + 1e-9) * 0.12
        mx.sfx(0.0, 'hit', 0.7); mx.sfx(0.6, 'stamp', 0.5)
        for kind, s0, _ in self.SEGS[1:]:
            mx.sfx(s0 - 0.05, 'whoosh', 0.3)
            if kind == 'level': mx.sfx(s0 + 0.3, 'stamp', 0.6); mx.sfx(s0 + 0.7, 'stamp', 0.6)
        for tl in self.TL:
            tm = tl['tm']
            for q in range(int(TMR)): mx.put(mx.fx, tm[0] + q, S.tick(q, 2400 if q < TMR - 3 else 3000), 0.6 if q < TMR - 3 else 0.85)
            mx.sfx(tm[1], 'ding', 0.6)
            if 'mem' in tl:
                for q in range(int(MEM)): mx.put(mx.fx, tl['mem'][0] + q, S.tick(9, 1800), 0.4)
        mx.sfx(self.END + 0.4, 'shimmer', 0.4)
        fx = snd.reverb(mx.fx, 0.3, 0.15); fx = fx / (np.max(np.abs(fx)) + 1e-9) * 0.28
        out = vo + bed + fx[:n]; x = np.arange(n) / SR; out *= np.clip((self.TOTAL - x) / 0.8, 0, 1)
        sf.write(path, (out / max(1.0, np.max(np.abs(out)) / 0.95)).astype(np.float32), SR, subtype='PCM_16')

# ------------------------------------------------------------------ thumbnail (1280x720)
def cover_classic(ep, vo, side):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, LW, LH); c = cairo.Context(surf)
    lbg(c, 3.0, ('#FFF1C9', '#FFB27A'), rays=True, rx=500, ry=560)
    owl(c, 0.3, 470, 600, 1.35, 'shock', 'shock', (0, 0.3), talk=0.6)
    c.save(); c.translate(1340, 300); c.rotate(-0.05)
    txt(c, 'IQ TEST', 0, 0, 260, RED, stroke=(1, 1, 1), sw=34); c.restore()
    c.save(); c.translate(1340, 520); c.rotate(-0.05); txt(c, '15 BRAIN TESTS', 0, 0, 104, INK, stroke=(1, 1, 1), sw=22); c.restore()
    for q, (name, col, _) in enumerate(LEVELS): chip(c, name, 1000 + q * 225, 720, 46, col)
    c.save(); c.translate(1340, 900); c.rotate(-0.04)
    rr_(c, -360, -70, 720, 140, 40); fs(c, YEL, 10); txt(c, 'CAN YOU GET 15/15?', 0, 4, 64, INK); c.restore()
    return surf

def _panel(show, gi):
    """the right-hand game panel of one test while its timer runs"""
    tl = show.TL[gi]; surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, LW, LH); c = cairo.Context(surf)
    c.save(); show.frame(c, int((tl['tm'][0] + 2.0) * FPS)); c.restore(); return surf

def cover_grid(ep, vo, side):
    """four real tests from the episode (easy to genius) in a 2x2 grid, the owl and IQ TEST beside them"""
    show = Long(ep, vo); surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, LW, LH); c = cairo.Context(surf)
    lbg(c, 3.0, ('#FFF1C9', '#FFB27A'), rays=True, rx=LW / 2, ry=LH / 2)
    gx = 820 if side > 0 else 60; picks = [0, 5, 10, len(show.TL) - 1]
    for q, gi in enumerate(picks):
        x = gx + (q % 2) * 520; y = 40 + (q // 2) * 520; sh = _panel(show, gi)
        c.save(); rr_(c, x, y, 500, 500, 30); c.clip(); c.translate(x, y); c.scale(500 / 930, 500 / 930); c.translate(-PX + 0, -10)
        c.set_source_surface(sh, 0, 0); c.paint(); c.restore()
        rr_(c, x, y, 500, 500, 30); c.set_source_rgba(*INK); c.set_line_width(9); c.stroke()
        chip(c, LEVELS[min(3, q)][0], x + 250, y + 470, 34, LEVELS[min(3, q)][1])
    lx = 400 if side > 0 else LW - 400
    c.save(); c.translate(lx, 190); c.rotate(-0.05 * side); txt(c, 'IQ TEST', 0, 0, 190, RED, stroke=(1, 1, 1), sw=28); c.restore()
    txt(c, '15 BRAIN TESTS', lx, 350, 76, INK, stroke=(1, 1, 1), sw=18)
    owl(c, 0.3, lx, 720, 1.0, 'think', 'think', (side * 0.8, -0.3))
    return surf

def cover_number(ep, vo, side):
    """one huge 15, the four level chips and the owl: the 'how far can you get?' cover"""
    show = Long(ep, vo); surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, LW, LH); c = cairo.Context(surf)
    nx = 640 if side > 0 else LW - 640; ox = LW - 330 if side > 0 else 330
    lbg(c, 3.0, ('#FFF1C9', '#FFB27A'), rays=True, rx=nx, ry=480)
    txt(c, '15', nx, 470, 560, RED, stroke=(1, 1, 1), sw=46)
    txt(c, 'BRAIN TESTS', nx, 800, 110, INK, stroke=(1, 1, 1), sw=22)
    for q, (name, col, _) in enumerate(LEVELS):
        chip(c, name, nx - 330 + q * 220, 940, 44, col)
    sh = _panel(show, len(show.TL) - 1)
    c.save(); c.translate(ox, 330); c.rotate(0.06 * side); rr_(c, -230, -230, 460, 460, 28); c.clip(); c.scale(460 / 930, 460 / 930); c.translate(-PX - 465, -475)
    c.set_source_surface(sh, 0, 0); c.paint(); c.restore()
    c.save(); c.translate(ox, 330); c.rotate(0.06 * side); rr_(c, -230, -230, 460, 460, 28); c.set_source_rgba(*INK); c.set_line_width(9); c.stroke()
    chip(c, 'GENIUS', 0, 215, 40, RED); c.restore()
    owl(c, 0.3, ox, 830, 0.75, 'shock', 'shock', (-side * 0.5, -0.3))
    return surf

COVERS = {'classic': cover_classic, 'grid': cover_grid, 'number': cover_number}
def thumbnail(ep, path, vo=None, recent=()):
    """the long video's 1280x720 cover: one of three looks, never one of the last two -> the look"""
    free = [k for k in COVERS if k not in [r for r in recent if r][-2:]] or list(COVERS)
    if vo is None: free = ['classic']
    look = free[ep.get('n', 0) % len(free)]; side = 1 if ep.get('n', 0) % 2 else -1
    surf = COVERS[look](ep, vo, side)
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1280, 720); o = cairo.Context(out); o.scale(1280 / LW, 720 / LH); o.set_source_surface(surf); o.paint()
    out.write_to_png(path); return look

# ------------------------------------------------------------------ render
def _part(ep_path, vo_dir, f0, f1, out):
    show = Long(json.load(open(ep_path)), vo_dir)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, LW, LH); c = cairo.Context(surf)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{LW}x{LH}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        c.save(); show.frame(c, f); c.restore(); surf.flush(); ff.stdin.write(bytes(surf.get_data()))
    ff.stdin.close()
    if ff.wait() != 0: raise RuntimeError('encoder failed')

def render(ep_path, vo_dir, out, parts=None):
    show = Long(json.load(open(ep_path)), vo_dir); d = os.path.dirname(os.path.abspath(out))
    parts = parts or max(2, min(8, (os.cpu_count() or 2) * 2))
    cuts = [show.NF * i // parts for i in range(parts + 1)]
    names = [os.path.join(d, f'lpart{i}.mp4') for i in range(parts)]
    ncpu = os.cpu_count() or 2; procs = []; bad = []
    for i in range(parts):
        procs.append(subprocess.Popen([sys.executable, os.path.abspath(__file__), 'part', ep_path, vo_dir, str(cuts[i]), str(cuts[i + 1]), names[i]]))
        if len(procs) >= ncpu: bad.append(procs.pop(0).wait())
    bad += [p.wait() for p in procs]
    if any(bad): raise RuntimeError(f'render part failed: {bad}')
    for i, nm in enumerate(names):
        _, nf = S.probe(nm)
        if abs(nf - (cuts[i + 1] - cuts[i])) > 1: raise RuntimeError(f'part {i} has {nf} frames, expected {cuts[i + 1] - cuts[i]}')
    lst = os.path.join(d, 'lparts.txt'); open(lst, 'w').write(''.join(f"file '{n}'\n" for n in names))
    wav = os.path.join(d, 'lmix.wav'); show.audio(wav)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-i', wav, '-c:v', 'copy',
                    '-af', 'loudnorm=I=-15:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out], check=True)
    dur, nf = S.probe(out)
    if abs(nf - show.NF) > 2 or dur < show.TOTAL - 0.5: raise RuntimeError(f'video incomplete: {dur:.1f}s/{nf} frames, expected {show.TOTAL:.1f}s/{show.NF}')
    for nm in names + [lst, wav]:
        try: os.remove(nm)
        except OSError: pass
    return show.TOTAL

def make(work_dir, n, seed, recent_covers=()):
    """one finished long episode in work_dir: ep.json, vo/, video.mp4, thumb.png -> the episode data"""
    os.makedirs(work_dir, exist_ok=True); ep_path = os.path.join(work_dir, 'ep.json')
    if os.path.exists(ep_path): ep = json.load(open(ep_path))
    else: ep = new_long(n, seed); json.dump(ep, open(ep_path, 'w'), indent=1, ensure_ascii=False)
    vo = os.path.join(work_dir, 'vo'); synth(ep, vo)
    png = os.path.join(work_dir, 'thumb.png'); ep['thumb_look'] = thumbnail(ep, png, vo, recent_covers)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', png, '-q:v', '2', os.path.join(work_dir, 'thumb.jpg')], check=True)   # YouTube wants a JPEG under 2 MB
    ep['seconds'] = render(ep_path, vo, os.path.join(work_dir, 'video.mp4'))
    return ep

def stills(ep_path, vo_dir, times, prefix):
    show = Long(json.load(open(ep_path)), vo_dir)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, LW, LH); c = cairo.Context(surf)
    for t in times:
        c.save(); show.frame(c, int(t * FPS)); c.restore(); surf.write_to_png(f'{prefix}_{t:06.1f}.png')
    return show

if __name__ == '__main__':
    if sys.argv[1] == 'part': _part(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6])
