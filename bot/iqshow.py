"""Professor Owl IQ test: builds one ~45 s episode (hook -> 3 famous brain tests -> score), voices it (Kokoro, male),
renders it in parallel parts with a quiet serious music bed, and checks the file is complete."""
import json, math, os, random, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, lfilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from iqkit import *
import iqgames as G
import iqsnd as snd

VOICE = 'am_michael'; VSR = 24000; SR = snd.SR; TMR = 3.0

# ------------------------------------------------------------------ the episode (pure data)
HOOKS = {'eyes': ("Stop! Your eyes will lie to you on number {k}. Let's test your brain!", 'YOUR EYES WILL LIE', 'ON #{k}', 'Your Eyes Will Lie on #{k}'),
         'fail': ("Stop! Your brain will fail number {k}. Let's test it!", 'YOUR BRAIN WILL', 'FAIL #{k}', 'Most People Fail #{k}'),
         None: ("Stop! Only geniuses get all three. Let's test your brain!", 'ONLY GENIUSES', 'GET ALL 3', 'Only Geniuses Get All 3')}

def new_episode(n, seed, recent=()):
    rng = random.Random(seed)
    games = G.pick_games(rng, recent)
    k = 2 if games[1].get('hook') else next((i + 1 for i, g in enumerate(games) if g.get('hook')), 0); hk = games[k - 1]['hook'] if k else None
    say_, l1, l2, ttl = HOOKS[hk]
    lines = [say_.format(k=k)]
    for g in games:
        g['li'] = {'intro': len(lines)}; lines.append(g['intro'])
        if g.get('q2'): g['li']['q2'] = len(lines); lines.append(g['q2'])
        g['li']['explain'] = len(lines); lines.append(g['explain'])
    lines.append('How many did you get? Comment your score!')
    title = f"{ttl.format(k=k)} 🦉 IQ Test #{n}"
    names = {'lines': 'the Muller-Lyer illusion', 'circles': 'the Ebbinghaus illusion', 'scales': 'balance scales', 'rotation': 'mental rotation',
             'stroop': 'the Stroop test', 'crt': 'a famous trick question', 'memory': 'a memory test', 'sequence': 'a number sequence',
             'matrix': 'a pattern matrix', 'squares': 'counting squares', 'clock': 'a clock puzzle'}
    desc = (f"Professor Owl's IQ Test #{n}: 3 famous brain tests in under a minute - " + ', '.join(names[g['type']] for g in games) +
            ".\nHow many did you get? Comment your score! New test every day.\n\n#iqtest #braintest #puzzle #brainteaser #shorts")
    tags = ['iq test', 'brain test', 'puzzle', 'brain teaser', 'riddles', 'optical illusion', 'quiz', 'professor owl', 'test your brain']
    return dict(n=n, seed=seed, hook=hk, hook_k=k, hook_l1=l1, hook_l2=l2.format(k=k), games=games, lines=lines, title=title, description=desc, tags=tags,
                mix=sorted(g['type'] for g in games))

def synth(ep, vo_dir):
    import voice
    os.makedirs(vo_dir, exist_ok=True)
    for i, t in enumerate(ep['lines']):
        p = os.path.join(vo_dir, f'{i:02d}.wav')
        if os.path.exists(p): continue
        s = voice._say(t, 1.0 if i == 0 else 0.94, VOICE)
        sf.write(p, s.astype(np.float32), VSR, subtype='PCM_16')

# ------------------------------------------------------------------ the show
class Show:
    def __init__(self, ep, vo_dir):
        self.ep = ep; self.AUD = [sf.read(os.path.join(vo_dir, f'{i:02d}.wav'))[0].astype(np.float32) for i in range(len(ep['lines']))]
        D = [len(a) / VSR for a in self.AUD]; self.EV = {}; t = 0.15
        def say(i, gap):
            nonlocal t; self.EV[i] = (t, t + D[i]); t += D[i] + gap
        def wait(d):
            nonlocal t; a = t; t += d; return (a, a + d)
        say(0, 0.35); self.TL = []
        for g in ep['games']:
            tl = {'g0': t - 0.1}; say(g['li']['intro'], 0.1); tl['intro'] = self.EV[g['li']['intro']]
            if 'q2' in g['li']: tl['mem'] = wait(3.0); t += 0.1; say(g['li']['q2'], 0.1); tl['q2'] = self.EV[g['li']['q2']]
            tl['tm'] = wait(TMR); t += 0.15; say(g['li']['explain'], 0.3); tl['explain'] = self.EV[g['li']['explain']]
            self.TL.append(tl)
        self.END = t - 0.1; say(len(ep['lines']) - 1, 0.7)
        self.TOTAL = round(t + 0.5, 2); self.NF = int(self.TOTAL * FPS)
        self.SEG = [0.0] + [tl['g0'] for tl in self.TL] + [self.END]
        self.CAPS = []
        for i, s in enumerate(ep['lines']):
            ws = s.split(); a, b = self.EV[i]; tot = sum(len(w) + 2 for w in ws); x = a; timed = []
            for w in ws: d = (b - a) * (len(w) + 2) / tot; timed.append((w, x, x + d)); x += d
            grp = []
            for w in timed:
                grp.append(w)
                if len(grp) == 3 or w[0][-1] in '.,!?': self.CAPS.append(grp); grp = []
            if grp: self.CAPS.append(grp)
        self.pal = [BGS[0]] + [BGS[1 + (i + ep['n']) % 5] for i in range(len(ep['games']))] + [BGS[6]]
        self.burst_at = {}

    def talk(self, tt):
        for i, (a, b) in self.EV.items():
            if a <= tt < b:
                k = int((tt - a) * VSR); s_ = self.AUD[i][max(0, k - 600):k + 600]
                return min(1.0, float(np.sqrt(np.mean(s_ ** 2))) * 9) if len(s_) else 0.0
        return 0.0

    def hook(self, c, tt):
        shake = 14 * math.exp(-tt * 9) if tt < 0.6 else 0
        c.save(); c.translate(math.sin(tt * 90) * shake, math.cos(tt * 70) * shake)
        stamp(c, 'STOP!', W / 2, 330, 240, RED, seg(tt, 0.0, 0.14))
        txt(c, self.ep['hook_l1'], W / 2, 560, fit(c, self.ep['hook_l1'], 88, 960), INK, stroke=(1, 1, 1), sw=16, a=seg(tt, 0.6, 0.8))
        stamp(c, self.ep['hook_l2'], W / 2, 720, 170, RED, seg(tt, 1.1, 1.25), 0.04)
        sh = tt < 1.8
        owl(c, tt, W / 2, 1240, 1.15, 'shock' if sh else 'happy', 'you' if sh else 'wave', (0, 0.3) if sh else (0.3, 0), hop=0.4 * math.exp(-tt * 6), talk=self.talk(tt))
        pill(c, f'IQ TEST #{self.ep["n"]} · 3 FAMOUS TESTS', W / 2, 1700, 44, SKY, k=seg(tt, 2.2, 2.5))
        c.restore()

    def end(self, c, tt):
        u = tt - self.END
        txt(c, 'HOW MANY', W / 2, 300, 110, INK, stroke=(1, 1, 1), sw=16, a=seg(u, 0.1, 0.4))
        txt(c, 'DID YOU GET?', W / 2, 430, 110, RED, stroke=(1, 1, 1), sw=16, a=seg(u, 0.3, 0.6))
        for k, (sc_, lab, col) in enumerate((('3/3', 'GENIUS BRAIN', GREEN), ('2/3', 'SHARP BRAIN', BLUE), ('0-1', 'SLEEPY BRAIN', YEL))):
            a = seg(u, 0.4 + k * 0.15, 0.7 + k * 0.15)
            if a <= 0: continue
            c.save(); c.translate(W / 2, 620 + k * 160); c.scale(back(a), back(a))
            rr_(c, -400, -62, 800, 124, 34); fs(c, (1, 1, 1), 8); c.new_path(); rr_(c, -390, -52, 200, 104, 28); fs(c, col, 6)
            txt(c, sc_, -290, 3, 62, (1, 1, 1)); txt(c, lab, 90, 3, 54, INK); c.restore()
        owl(c, tt, W / 2, 1250, 0.85, 'proud', 'cheer', hop=abs(math.sin(u * 4.5)) * 0.5, talk=self.talk(tt))
        pill(c, 'NEW TEST EVERY DAY', W / 2, 1760, 46, SKY, k=seg(u, 1.0, 1.3))

    def frame(self, c, f):
        tt = f / FPS; i = max(k for k in range(len(self.SEG)) if self.SEG[k] <= tt); ng = len(self.TL)
        background(c, tt, self.pal[i], rays=(i == 0))
        u = tt - self.SEG[i]; slide = (1 - eout(min(1, u / 0.35))) if i > 0 else 0
        tl = self.TL[i - 1] if 0 < i <= ng else None
        rv = tl['tm'][1] if tl else None
        zoom = 1 + (0.035 * math.sin(math.pi * seg(tt, rv, rv + 0.35)) if rv else 0)
        c.save(); c.translate(W / 2 + slide * W * 0.9, H / 2); c.scale(zoom, zoom); c.translate(-W / 2, -H / 2)
        if i == 0: self.hook(c, tt)
        elif i <= ng:
            g = self.ep['games'][i - 1]
            game_title(c, tt, tl['g0'], i, g['title'])
            p = G.DRAW[g['type']](c, tt, g, tl)
            if p: self.burst_at[i] = (p[0] + slide * W * 0.9 * 0, p[1])
        else: self.end(c, tt)
        c.restore()
        if tl:
            tm = tl['tm']; thinking = tm[0] <= tt < tm[1]; cheer = 0 <= tt - tm[1] < 1.3
            hop = math.sin(math.pi * seg(tt, tm[1], tm[1] + 0.45)) + 0.5 * math.sin(math.pi * seg(tt, tm[1] + 0.45, tm[1] + 0.8))
            owl(c, tt, 245, 1690, 0.8, 'think' if thinking else ('proud' if cheer else 'happy'), 'think' if thinking else ('cheer' if cheer else 'point'),
                (0.5, -0.5) if thinking else (0.8, -0.2), hop=hop * 0.6, tilt=0.08 * math.sin(tt * 3) if thinking else 0.0, talk=self.talk(tt))
            timer(c, 830, 1690, tt, tm)
            if i in self.burst_at: burst(c, tt, tm[1], *self.burst_at[i])
        captions(c, tt, self.CAPS, 1395 if tl else (1830 if i == 0 else 1560))
        if tt > self.TOTAL - 0.35: c.set_source_rgba(0, 0, 0, seg(tt, self.TOTAL - 0.35, self.TOTAL)); c.paint()

    # -------------------------------------------------------------- sound: clear male voice over a quiet, serious thinking bed
    def audio(self, path):
        n = int(self.TOTAL * SR); mx = snd.Mixer(self.TOTAL)
        vo = np.zeros(n, np.float32)
        for i, (a, b) in self.EV.items():
            x = self.AUD[i]; up = np.interp(np.arange(int(len(x) * SR / VSR)) * VSR / SR, np.arange(len(x)), x).astype(np.float32)
            s0 = int(a * SR); vo[s0:s0 + len(up)] += up[:n - s0]
        vo = hpf(vo, 90); vo = vo + 0.35 * bpf(vo, 2200, 5000); vo = np.tanh(vo * 2.2) / np.tanh(2.2); vo = vo / (np.max(np.abs(vo)) + 1e-9) * 0.9
        bed = serious_bed(n, self.TOTAL)
        duck = np.convolve((np.abs(vo) > 0.02).astype(np.float32), np.ones(6000) / 6000, 'same'); bed *= 1 - 0.7 * np.clip(duck * 3, 0, 1)
        bed = bed / (np.max(np.abs(bed)) + 1e-9) * 0.12
        mx.sfx(0.0, 'hit', 0.8); mx.sfx(0.02, 'thud', 0.8); mx.sfx(1.1, 'stamp', 0.6)
        for s0 in self.SEG[1:]: mx.sfx(s0 - 0.05, 'whoosh', 0.3)
        for tl in self.TL:
            tm = tl['tm']
            for q in range(3): mx.put(mx.fx, tm[0] + q, tick(q, 2400 if q < 2 else 3000), 0.8)
            mx.sfx(tm[1], 'ding', 0.6)
            if 'mem' in tl:
                for q in range(3): mx.put(mx.fx, tl['mem'][0] + q, tick(9, 1800), 0.4)
        mx.sfx(self.END + 0.4, 'shimmer', 0.4)
        fx = snd.reverb(mx.fx, 0.3, 0.15); fx = fx / (np.max(np.abs(fx)) + 1e-9) * 0.28
        out = vo + bed + fx[:n]; x = np.arange(n) / SR; out *= np.clip((self.TOTAL - x) / 0.6, 0, 1)
        sf.write(path, (out / max(1.0, np.max(np.abs(out)) / 0.95)).astype(np.float32), SR, subtype='PCM_16')

def bpf(x, lo, hi): b, a = butter(2, [lo / (SR / 2), hi / (SR / 2)], 'band'); return lfilter(b, a, x).astype(np.float32)
def lpf(x, f): b, a = butter(2, f / (SR / 2), 'low'); return lfilter(b, a, x).astype(np.float32)
def hpf(x, f): b, a = butter(2, f / (SR / 2), 'high'); return lfilter(b, a, x).astype(np.float32)
def tick(seed=1, f=3000):
    n = int(0.05 * SR); x = np.arange(n) / SR
    return (bpf(snd.noise(n, seed), f * 0.7, min(f * 1.4, 20000)) * np.exp(-x * 120)).astype(np.float32)

def serious_bed(n, T):
    out = np.zeros(n, np.float32)
    chords = [(110.0, 130.8, 164.8), (87.3, 110.0, 130.8), (98.0, 123.5, 146.8), (82.4, 103.8, 123.5)]; bar = 4.0
    for b in range(int(T / bar) + 1):
        s0 = int(b * bar * SR); m = min(n - s0, int((bar + 1.0) * SR))
        if m <= 0: break
        tt = np.arange(m) / SR; env = np.minimum(1, tt / 1.2) * np.clip((bar + 1.0 - tt) / 1.2, 0, 1)
        for f in chords[b % 4]:
            for det in (0.997, 1.003): out[s0:s0 + m] += ((np.sin(TAU * f * det * tt) * 0.5 + 0.18 * np.sin(TAU * 2 * f * det * tt)) * env * 0.05).astype(np.float32)
    out = lpf(out, 900)
    for k in range(int(T)):
        s0 = int(k * SR); m = min(n - s0, int(0.35 * SR)); tt = np.arange(m) / SR
        out[s0:s0 + m] += (np.sin(TAU * 55 * tt) * np.exp(-tt * 12) * 0.12).astype(np.float32)
    mel = [659.3, 523.3, 587.3, 493.9, 440.0, 523.3]
    for k in range(0, int(T / 2.0), 2):
        s0 = int((k * 2.0 + 0.5) * SR); m = min(n - s0, int(1.6 * SR))
        if m <= 0: break
        tt = np.arange(m) / SR; f = mel[(k // 2) % len(mel)]
        out[s0:s0 + m] += ((np.sin(TAU * f * tt) + 0.3 * np.sin(TAU * 2 * f * tt)) * np.exp(-tt * 3.5) * 0.04).astype(np.float32)
    return out

# ------------------------------------------------------------------ render
def _part(ep_path, vo_dir, f0, f1, out):
    show = Show(json.load(open(ep_path)), vo_dir)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        c.save(); c.set_operator(cairo.OPERATOR_OVER); show.frame(c, f); c.restore(); surf.flush(); ff.stdin.write(bytes(surf.get_data()))
    ff.stdin.close()
    if ff.wait() != 0: raise RuntimeError('encoder failed')

def probe(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_packets:format=duration',
                        '-of', 'json', path], capture_output=True, text=True)
    js = json.loads(r.stdout or '{}')
    return float(js.get('format', {}).get('duration', 0)), int((js.get('streams') or [{}])[0].get('nb_read_packets', 0))

def render(ep_path, vo_dir, out, parts=None):
    show = Show(json.load(open(ep_path)), vo_dir); d = os.path.dirname(os.path.abspath(out))
    parts = parts or max(1, min(4, os.cpu_count() or 2))
    cuts = [show.NF * i // parts for i in range(parts + 1)]
    names = [os.path.join(d, f'part{i}.mp4') for i in range(parts)]
    ps = [subprocess.Popen([sys.executable, os.path.abspath(__file__), 'part', ep_path, vo_dir, str(cuts[i]), str(cuts[i + 1]), names[i]]) for i in range(parts)]
    bad = [p.wait() for p in ps]
    if any(bad): raise RuntimeError(f'render part failed: {bad}')
    for i, nm in enumerate(names):
        _, nf = probe(nm)
        if abs(nf - (cuts[i + 1] - cuts[i])) > 1: raise RuntimeError(f'part {i} has {nf} frames, expected {cuts[i + 1] - cuts[i]}')
    lst = os.path.join(d, 'parts.txt'); open(lst, 'w').write(''.join(f"file '{n}'\n" for n in names))
    wav = os.path.join(d, 'mix.wav'); show.audio(wav)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-i', wav, '-c:v', 'copy',
                    '-af', 'loudnorm=I=-15:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out], check=True)
    dur, nf = probe(out)
    if abs(nf - show.NF) > 2 or dur < show.TOTAL - 0.5: raise RuntimeError(f'video incomplete: {dur:.1f}s/{nf} frames, expected {show.TOTAL:.1f}s/{show.NF}')
    for nm in names + [lst, wav]:
        try: os.remove(nm)
        except OSError: pass
    return show.TOTAL

def make(work_dir, n, seed, recent=(), recent_covers=()):
    """one finished episode in work_dir: ep.json, vo/, video.mp4 -> the episode data (title, description, tags, ...)"""
    os.makedirs(work_dir, exist_ok=True); ep_path = os.path.join(work_dir, 'ep.json')
    if os.path.exists(ep_path): ep = json.load(open(ep_path))
    else: ep = new_episode(n, seed, recent); json.dump(ep, open(ep_path, 'w'), indent=1, ensure_ascii=False)
    vo = os.path.join(work_dir, 'vo'); synth(ep, vo)
    ep['seconds'] = render(ep_path, vo, os.path.join(work_dir, 'video.mp4'))
    try: ep['thumb_look'] = thumbnail(ep_path, vo, os.path.join(work_dir, 'thumb.png'), recent_covers)
    except Exception as e: print('thumbnail failed:', str(e)[:200], flush=True)
    return ep

def _game_shot(show, gi):
    """the game screen while its timer runs (puzzle + answers, no captions, answer not shown)"""
    tl = show.TL[gi]; f = int((tl['tm'][0] + 1.2) * FPS)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf); c.save(); show.frame(c, f); c.restore(); return surf

def cover_hook(show, out, side):
    tt = 2.7; surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
    background(c, tt, show.pal[0], rays=True); show.hook(c, tt); surf.write_to_png(out)

def cover_peek(show, out, side):
    """the hardest game itself, as a framed card, with the hook line above: 'can you solve this?'"""
    ep = show.ep; gi = (ep['hook_k'] - 1) if ep.get('hook_k') else 1; shot = _game_shot(show, gi)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
    background(c, 0.5, show.pal[0], rays=True)
    l1, l2 = ep.get('hook_l1') or 'CAN YOU', ep.get('hook_l2') or 'SOLVE IT?'
    txt(c, l1, W / 2, 150, fit(c, l1, 90, 980), INK, stroke=(1, 1, 1), sw=16); stamp(c, l2, W / 2, 285, 150, RED, 1.0, -0.04 * side)
    c.save(); c.translate(W / 2, 1190); c.rotate(0.025 * side); c.scale(0.74, 0.74); c.translate(-W / 2, -H / 2 - 200)
    rr_(c, 40, 190, W - 80, 1250, 46); c.set_source_rgba(0, 0, 0, 0.18); c.fill()
    c.save(); rr_(c, 30, 170, W - 60, 1250, 46); c.clip(); c.set_source_surface(shot, 0, 0); c.paint(); c.restore()
    rr_(c, 30, 170, W - 60, 1250, 46); c.set_source_rgba(*INK); c.set_line_width(14); c.stroke(); c.restore()
    owl(c, 0.3, W / 2 + side * 330, 1690, 0.62, 'think', 'think', (-side * 0.6, -0.5))
    pill(c, f"IQ TEST #{ep['n']}", W / 2 - side * 230, 1780, 46, SKY)
    surf.write_to_png(out)

def cover_trio(show, out, side):
    """all three games as small cards, one under the other: '3 tests, can you get all 3?'"""
    ep = show.ep; surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
    background(c, 0.5, show.pal[-1], rays=True)
    stamp(c, 'CAN YOU GET 3/3?', W / 2, 150, 110, RED, 1.0, -0.03 * side)
    for i in range(min(3, len(show.TL))):
        shot = _game_shot(show, i); y = 300 + i * 470; x = 60 if side > 0 else 300
        c.save(); rr_(c, x, y, 720, 420, 34); c.clip(); c.translate(x, y); c.scale(720 / 960, 720 / 960); c.translate(-60, -400)
        c.set_source_surface(shot, 0, 0); c.paint(); c.restore()
        rr_(c, x, y, 720, 420, 34); c.set_source_rgba(*INK); c.set_line_width(10); c.stroke()
        pill(c, f'TEST {i + 1}', x + 120, y + 10, 40, [GREEN, BLUE, RED][i])
    owl(c, 0.3, W / 2 + side * 380, 1640, 0.62, 'happy', 'point', (-side, -0.3))
    pill(c, f"IQ TEST #{ep['n']}", W / 2, 1810, 46, SKY)
    surf.write_to_png(out)

COVERS = {'hook': cover_hook, 'peek': cover_peek, 'trio': cover_trio}
def thumbnail(ep_path, vo_dir, out, recent=()):
    """the Short's cover: one of three looks, never one of the last two covers' looks; the side flips by episode -> the look"""
    show = Show(json.load(open(ep_path)), vo_dir); n = show.ep.get('n', 0)
    free = [k for k in COVERS if k not in [r for r in recent if r][-2:]] or list(COVERS)
    look = free[(n * 7 + show.ep.get('seed', 0)) % len(free)]; side = 1 if n % 2 else -1
    COVERS[look](show, out, side); return look

def stills(ep_path, vo_dir, times, prefix):
    show = Show(json.load(open(ep_path)), vo_dir)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
    for t in times:
        c.save(); show.frame(c, int(t * FPS)); c.restore(); surf.write_to_png(f'{prefix}_{t:05.1f}.png')
    return show

if __name__ == '__main__':
    if sys.argv[1] == 'part': _part(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6])
