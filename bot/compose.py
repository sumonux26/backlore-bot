"""Backlore video composer: still images + voice lines -> finished Short (9:16) or long video (16:9).

Episode JSON (made by script.py):
  {"title": ..., "hook_banner": "LONDON BRIDGE IS IN ARIZONA?!",
   "lines": [{"t": "...", "img": "s1", "label": "1968", "gap": 0.1,
              "rewind": {"from": 2026, "to": 1831, "place": "LONDON"}}, ...]}
Voice: <vo_dir>/<NN>.wav (24 kHz mono, one per line). Images: <img_dir>/<img>.(png|jpg).

Look: Ken Burns moves that never repeat back to back, punch-in on cuts, hook banner,
count-up labels, word-by-word captions, a "dial back the years" rewind with soft ticks,
soft music bed that ducks under the voice. No hiss/noise sounds.
"""
import json, math, os, random, re, subprocess, sys, wave
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

FPS, SR = 30, 24000
GAP, LEAD, TAIL, REW = 0.32, 0.10, 1.2, 1.25
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'fonts')
def _font(name, fallback):
    p = os.path.join(FONT_DIR, name)
    return p if os.path.exists(p) else fallback
ANTON = _font('Anton-Regular.ttf', '/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf')
INTER = _font('Inter-ExtraBold.otf', '/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf')

def ease(u): u = min(1, max(0, u)); return u * u * (3 - 2 * u)

def wav_read(p):
    with wave.open(p) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        assert w.getframerate() == SR, p
        return a

# ------------------------------------------------------------------ text helpers
def rgba_text_box(text, font, size, fg, bg, pad=(34, 18), radius=22, stroke=0):
    f = ImageFont.truetype(font, size)
    bb = f.getbbox(text, stroke_width=stroke)
    w, h = bb[2] - bb[0] + pad[0] * 2, bb[3] - bb[1] + pad[1] * 2
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if bg: d.rounded_rectangle([0, 0, w - 1, h - 1], radius, fill=bg)
    d.text((pad[0] - bb[0], pad[1] - bb[1]), text, font=f, fill=fg, stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    return np.array(im)

def rotate_rgba(rgba, deg):
    h, w = rgba.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), deg, 1.0)
    cos, sin = abs(M[0, 0]), abs(M[0, 1]); nw, nh = int(h * sin + w * cos), int(h * cos + w * sin)
    M[0, 2] += nw / 2 - w / 2; M[1, 2] += nh / 2 - h / 2
    return cv2.warpAffine(rgba, M, (nw, nh), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))

def scale_rgba(rgba, s):
    if abs(s - 1) < 1e-3: return rgba
    h, w = rgba.shape[:2]
    return cv2.resize(rgba, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_LINEAR)

BRAND = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'brand', 'mark.png')

CINZEL = _font('Cinzel.ttf', INTER)

def watermark_rgba(k=1.0, name='BACKLORE'):
    """small hourglass mark + channel name, burned into every frame so re-uploads still credit Backlore"""
    size = int(60 * k)
    f = ImageFont.truetype(CINZEL, int(40 * k))
    try: f.set_variation_by_axes([800])
    except Exception: pass
    sp = int(6 * k)  # letter spacing
    widths = [f.getbbox(ch, stroke_width=3)[2] for ch in name]
    bb = f.getbbox(name, stroke_width=3); th = bb[3] - bb[1]
    tw = sum(widths) + sp * (len(name) - 1)
    w, h = size + int(14 * k) + tw + 8, max(size, th) + 8
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if os.path.exists(BRAND):
        im.alpha_composite(Image.open(BRAND).convert('RGBA').resize((size, size), Image.LANCZOS), (0, (h - size) // 2))
    x = size + int(14 * k); y = (h - th) // 2 - bb[1]
    for ch, cw in zip(name, widths):
        d.text((x, y), ch, font=f, fill=(255, 226, 150, 255), stroke_width=3, stroke_fill=(0, 0, 0, 210)); x += cw + sp
    return np.array(im)

SEPIA = np.float32([[0.131, 0.534, 0.272], [0.168, 0.686, 0.349], [0.189, 0.769, 0.393]])

# ------------------------------------------------------------------ composer
class Composer:
    def __init__(self, ep, vo_dir, img_dir, fmt='short'):
        self.ep, self.vo_dir, self.img_dir, self.fmt = ep, vo_dir, img_dir, fmt
        self.W, self.H = (1080, 1920) if fmt == 'short' else (1920, 1080)
        W, H = self.W, self.H
        self.k = 1.0 if fmt == 'short' else 0.62          # text size factor
        self.rng = random.Random(ep.get('title', 'x'))
        # timeline
        t = LEAD; self.tl = []
        for i, l in enumerate(ep['lines']):
            a = wav_read(os.path.join(vo_dir, f'{i:02d}.wav'))
            self.tl.append(dict(l, i=i, start=t, dur=len(a) / SR, audio=a))
            t += len(a) / SR + l.get('gap', GAP) + (REW if l.get('rewind') else 0)
        self.total = t - GAP + TAIL
        self.nf = int(self.total * FPS)
        self.rw = None
        for k, l in enumerate(self.tl):
            if l.get('rewind') and k + 1 < len(self.tl):
                self.rw = (l['start'] + l['dur'] + 0.05, self.tl[k + 1]['start'] - 0.1, k, l['rewind'])
        for k, l in enumerate(self.tl):
            l['shot_start'] = 0.0 if k == 0 else l['start'] - 0.12
            l['shot_end'] = self.tl[k + 1]['start'] - 0.12 if k + 1 < len(self.tl) else self.total
        self.plan_shots()
        self.plan_captions()
        # overlays
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        vig = 1 - 0.38 * np.clip(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2, 0, 1)
        grad = np.clip((yy - H * 0.55) / (H * 0.45), 0, 1) * 0.45
        self.shade = (vig * (1 - grad))[..., None].astype(np.float32)
        hb = ep.get('hook_banner') or ''
        self.hook = rotate_rgba(rgba_text_box(hb, ANTON, int(78 * self.k), (20, 20, 20, 255), (255, 214, 0, 255),
                                              pad=(int(40 * self.k), int(22 * self.k))), 2.0) if hb else None
        if self.hook is not None and fmt == 'short' and self.hook.shape[1] > W - 70:  # long banners shrink to fit the screen
            self.hook = scale_rgba(self.hook, (W - 70) / self.hook.shape[1])
        self.capf = ImageFont.truetype(ANTON, int(104 * self.k))
        self.wm = watermark_rgba(1.0 if fmt == 'short' else 0.8)
        self.imgs, self.capc, self.labc, self.yearc = {}, {}, {}, {}
        self.grain = [np.random.default_rng(j).normal(0, 14, (H // 2, W // 2)).astype(np.float32) for j in range(6)]
        if self.rw:
            place = (self.rw[3].get('place') or '').upper()
            self.lon = rgba_text_box(place, ANTON, int(120 * self.k), (255, 236, 190, 255), None, pad=(20, 6), stroke=8) if place else None

    # ---- camera: a different move per line, never the same twice in a row
    MOVES = ['push', 'pull', 'pan_l', 'pan_r', 'tilt_up', 'tilt_down', 'push_corner']
    def plan_shots(self):
        prev = None
        for k, l in enumerate(self.tl):
            same_img = k > 0 and self.tl[k - 1]['img'] == l['img']
            opts = [m for m in self.MOVES if m != prev]
            if same_img: opts = [m for m in opts if m in ('pan_l', 'pan_r', 'tilt_up', 'tilt_down', 'pull')]
            m = l.get('move') or self.rng.choice(opts); prev = m
            cx, cy = self.rng.uniform(0.42, 0.58), self.rng.uniform(0.40, 0.56)
            z = self.rng.uniform(1.15, 1.35)
            d = self.rng.uniform(0.10, 0.18)
            if m == 'push': s = ((cx, cy), (cx, cy - 0.02), 1.0, z)
            elif m == 'pull': s = ((cx, cy), (cx, cy + 0.02), z, 1.02)
            elif m == 'pan_l': s = ((0.5 + d, cy), (0.5 - d, cy), z + 0.1, z + 0.1)
            elif m == 'pan_r': s = ((0.5 - d, cy), (0.5 + d, cy), z + 0.1, z + 0.1)
            elif m == 'tilt_up': s = ((cx, 0.5 + d), (cx, 0.5 - d), z + 0.1, z + 0.1)
            elif m == 'tilt_down': s = ((cx, 0.5 - d), (cx, 0.5 + d), z + 0.1, z + 0.1)
            else:
                tx, ty = self.rng.choice([(0.35, 0.4), (0.65, 0.4), (0.35, 0.62), (0.65, 0.62)])
                s = ((0.5, 0.5), (tx, ty), 1.0, z + 0.1)
            l['shot'] = s

    def img(self, name):
        if name not in self.imgs:
            p = None
            for ext in ('.png', '.jpg', '.jpeg', '.webp'):
                q = os.path.join(self.img_dir, name + ext)
                if os.path.exists(q): p = q; break
            a = cv2.imread(p) if p else None
            if a is None: a = np.full((self.H, self.W, 3), 40, np.uint8)
            # cover the frame, then pre-upscale so moves mostly downscale
            s = max(self.W / a.shape[1], self.H / a.shape[0]) * 1.7
            a = cv2.resize(a, (int(a.shape[1] * s), int(a.shape[0] * s)), interpolation=cv2.INTER_CUBIC)
            bl = cv2.GaussianBlur(a, (0, 0), 1.2); a = cv2.addWeighted(a, 1.35, bl, -0.35, 0)
            self.imgs[name] = a
        return self.imgs[name]

    def shot_frame(self, k, tt):
        W, H = self.W, self.H
        l = self.tl[k]; c0, c1, z0, z1 = l['shot']
        u = ease((tt - l['shot_start']) / max(0.1, l['shot_end'] - l['shot_start']))
        cx = c0[0] + (c1[0] - c0[0]) * u; cy = c0[1] + (c1[1] - c0[1]) * u; z = z0 + (z1 - z0) * u
        if k == 0 and tt < 0.7: z *= 1 + 0.22 * (1 - ease(tt / 0.7))   # fast zoom on the first frame: motion from 0:00
        p = (tt - l['shot_start']) / 0.28
        if 0 <= p < 1 and k > 0 and self.tl[k - 1]['img'] != l['img']: z *= 1 + 0.07 * (1 - ease(p))
        src = self.img(l['img']); sh, sw = src.shape[:2]
        s = z * max(W / sw, H / sh)
        vx, vy = W / 2 / s, H / 2 / s
        px = min(max(cx * sw, vx), sw - vx); py = min(max(cy * sh, vy), sh - vy)
        M = np.float32([[s, 0, W / 2 - px * s], [0, s, H / 2 - py * s]])
        return cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    # ---- captions
    def plan_captions(self):
        chunks = []
        for l in self.tl:
            ws = l['t'].split()
            wt = [len(re.sub(r'\W', '', w)) + 2.2 + (3.5 if re.search(r'[.,!?]$', w) else 0) for w in ws]
            tot = sum(wt) or 1; acc = 0; cur = []; span = l['dur'] * 0.97
            for w, x in zip(ws, wt):
                cur.append((w, l['start'] + acc / tot * span, l['start'] + (acc + x) / tot * span)); acc += x
                if len(cur) == 3 or re.search(r'[.,!?]$', w): chunks.append(cur); cur = []
            if cur: chunks.append(cur)
        self.chunks = []
        for k, c in enumerate(chunks):
            nxt = chunks[k + 1][0][1] if k + 1 < len(chunks) else c[-1][2] + 0.4
            self.chunks.append((c[0][1], min(nxt, c[-1][2] + 0.45), c))

    def caption(self, ci, active):
        key = (ci, active)
        if key in self.capc: return self.capc[key]
        W = self.W; CF = self.capf; st = max(5, int(10 * self.k))
        parts = [(w[0].upper(), CF.getbbox(w[0].upper(), stroke_width=st)) for w in self.chunks[ci][2]]
        sp = int(26 * self.k)
        tw = sum(b[2] - b[0] for _, b in parts) + sp * (len(parts) - 1)
        half = len(parts) // 2 + len(parts) % 2
        rows = [parts] if tw <= W - 120 else [parts[:half], parts[half:]]
        lh = int(132 * self.k)
        im = Image.new('RGBA', (W, lh * len(rows) + 30), (0, 0, 0, 0)); d = ImageDraw.Draw(im); j = 0
        for r, row in enumerate(rows):
            x = (W - (sum(b[2] - b[0] for _, b in row) + sp * (len(row) - 1))) / 2
            for w, bb in row:
                col = (255, 214, 0, 255) if j == active else (255, 255, 255, 255)
                d.text((x - bb[0], r * lh + 10 - bb[1] + (lh - (bb[3] - bb[1])) / 2), w, font=CF, fill=col, stroke_width=st, stroke_fill=(0, 0, 0, 255))
                x += bb[2] - bb[0] + sp; j += 1
        self.capc[key] = np.array(im); return self.capc[key]

    def label_img(self, s):
        if s not in self.labc:
            self.labc[s] = rgba_text_box(s, INTER, int(76 * self.k), (255, 255, 255, 255), (200, 30, 40, 235),
                                         pad=(int(36 * self.k), int(20 * self.k)), radius=16)
        return self.labc[s]

    def label_text(self, l, tt):
        s = str(l['label'])
        m = re.match(r'^(\$|£|€)?([\d,]+)(.*)$', s)
        if m and ',' in m.group(2):
            n = int(m.group(2).replace(',', '')); v = int(n * ease((tt - l['start']) / 1.4))
            return f"{m.group(1) or ''}{v:,}{m.group(3)}"
        return s

    def year_img(self, y):
        if y not in self.yearc:
            self.yearc[y] = rgba_text_box(str(y), ANTON, int(260 * self.k), (255, 255, 255, 255), None, pad=(20, 6), stroke=14)
        return self.yearc[y]

    # ---- rewind
    def rewind_year(self, tt):
        r0, r1, _, spec = self.rw
        u = ease((tt - r0) / ((r1 - r0) * 0.8))
        return int(round(spec.get('from', 2026) + (spec['to'] - spec.get('from', 2026)) * u))

    def sepia(self, fr, amt):
        if amt <= 0.01: return fr
        return cv2.addWeighted(np.clip(cv2.transform(fr, SEPIA), 0, 255).astype(np.uint8), amt, fr, 1 - amt, 0)

    def film(self, fr, tt, amt):
        g = cv2.resize(self.grain[int(tt * FPS) % 6], (self.W, self.H), interpolation=cv2.INTER_NEAREST)
        out = fr.astype(np.float32) * (1 + 0.06 * math.sin(tt * 47) * amt) + g[..., None] * amt
        return np.clip(out, 0, 255).astype(np.uint8)

    def zoom_blur(self, fr, z, amt):
        acc = np.zeros(fr.shape, np.float32)
        for j in range(5):
            M = cv2.getRotationMatrix2D((self.W / 2, self.H / 2), 0, z * (1 + amt * j / 4))
            acc += cv2.warpAffine(fr, M, (self.W, self.H), borderMode=cv2.BORDER_REFLECT)
        return (acc / 5).astype(np.uint8)

    def rewind_frame(self, tt):
        r0, r1, k, _ = self.rw; u = (tt - r0) / (r1 - r0)
        if u < 0.5:
            v = ease(u / 0.5); fr = self.sepia(self.zoom_blur(self.shot_frame(k, r0), 1 + 0.5 * v, 0.12 * v), v)
        else:
            v = ease((u - 0.5) / 0.5)
            fr = self.sepia(self.zoom_blur(self.shot_frame(k + 1, self.tl[k + 1]['shot_start'] + 0.01), 1.5 - 0.5 * v, 0.12 * (1 - v)), 1)
        fr = (fr.astype(np.float32) * (1 - 0.35 * math.sin(math.pi * u))).astype(np.uint8)
        return self.film(fr, tt, 1.0)

    # ---- frame
    def frame(self, f):
        W, H, tt = self.W, self.H, f / FPS
        k = max([i for i, l in enumerate(self.tl) if l['shot_start'] <= tt] or [0])
        rw = self.rw; in_rw = bool(rw) and rw[0] <= tt < rw[1]
        if in_rw: fr = self.rewind_frame(tt)
        else:
            fr = self.shot_frame(k, tt)
            if rw and rw[1] <= tt < rw[1] + 1.6:
                q = 1 - ease((tt - rw[1]) / 1.6); fr = self.film(self.sepia(fr, q), tt, q)
        fr = (fr.astype(np.float32) * self.shade).astype(np.uint8)
        if self.hook is not None:   # on screen from the very first frame, with a quick punch
            hp = 1.0
            room = max(0.0, min(0.14, (W - 24) / self.hook.shape[1] - 1))
            hb = scale_rgba(self.hook, 1.0 + room * (1 - ease(tt / 0.3)))
            y = (190 if self.fmt == 'short' else 70) - hb.shape[0] / 2 + 40 * self.k
            x = (W - hb.shape[1]) / 2 if self.fmt == 'short' else 60
            paste(fr, hb, x, y, hp)
        l = self.tl[k]
        if l.get('label') and l['start'] - 0.1 <= tt < l['start'] + l['dur'] + 0.2 and not in_rw:
            li = self.label_img(self.label_text(l, tt))
            u = ease((tt - l['start'] + 0.1) / 0.35)
            o = 1 - ease((tt - (l['start'] + l['dur'])) / 0.2) if tt > l['start'] + l['dur'] else 1
            ly = 380 if self.fmt == 'short' else 170
            paste(fr, li, 60 - (1 - u) * (li.shape[1] + 80), ly, min(u, o))
        if rw and (in_rw or rw[1] <= tt < rw[1] + 0.45):
            u = (tt - rw[0]) / (rw[1] - rw[0])
            fade = 1 if in_rw else 1 - ease((tt - rw[1]) / 0.45)
            yi = self.year_img(self.rewind_year(tt) if in_rw else rw[3]['to'])
            paste(fr, yi, (W - yi.shape[1]) / 2, H / 2 - yi.shape[0] / 2 - 40 * self.k, min(1, u * 6) * fade)
            if u > 0.7 and self.lon is not None:
                paste(fr, self.lon, (W - self.lon.shape[1]) / 2, H / 2 - yi.shape[0] / 2 - 40 * self.k - self.lon.shape[0] + 10,
                      ease((u - 0.7) / 0.25) * fade)
        for ci, (a, b, ws) in enumerate(self.chunks):
            if a <= tt < b:
                act = max([j for j, w in enumerate(ws) if w[1] <= tt] or [0])
                cimg = scale_rgba(self.caption(ci, act), 0.85 + 0.15 * ease((tt - a) / 0.12))
                cy = 1180 if self.fmt == 'short' else 880
                paste(fr, cimg, (W - cimg.shape[1]) / 2, cy - cimg.shape[0] / 2)
                break
        # watermark: short = centred between the captions and the platform's title area (hard to crop); long = bottom right
        wm = self.wm
        if self.fmt == 'short': paste(fr, wm, (W - wm.shape[1]) / 2, 1390, 0.62)
        else: paste(fr, wm, W - wm.shape[1] - 40, H - wm.shape[0] - 36, 0.62)
        if tt > self.total - 0.6:
            fr = (fr.astype(np.float32) * max(0, (self.total - tt) / 0.6)).astype(np.uint8)
        return fr

    # ---- audio
    def audio(self, path):
        n = int(self.total * SR); voice = np.zeros(n, np.float32)
        for l in self.tl:
            s = int(l['start'] * SR); voice[s:s + len(l['audio'])] += l['audio'][:max(0, n - s)]
        tt = np.arange(n) / SR
        chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (130.81, 196.0, 261.63), (196.0, 246.94, 293.66)]
        mus = np.zeros(n, np.float32); seg = 4.0
        for ci in range(int(self.total / seg) + 1):
            a, b = int(ci * seg * SR), min(n, int((ci + 1) * seg * SR + 0.6 * SR))
            if a >= n: break
            x = tt[a:b] - ci * seg
            env = np.minimum(1, x / 0.8) * np.minimum(1, np.maximum(0, (seg + 0.6 - x) / 0.8))
            for f0 in chords[ci % 4]:
                mus[a:b] += (np.sin(2 * np.pi * f0 * tt[a:b]) * 0.5 + np.sin(np.pi * f0 * tt[a:b]) * 0.35) * env
            for j, f0 in enumerate(chords[ci % 4] * 2):
                st = a + int(j * 0.5 * SR)
                if st >= b: break
                m = min(b - st, int(1.2 * SR)); y = np.arange(m) / SR
                mus[st:st + m] += np.sin(4 * np.pi * f0 * y) * np.exp(-y * 4) * 0.35
        mus = mus / (np.abs(mus).max() + 1e-6) * 0.09
        win = int(0.25 * SR)
        env = np.convolve((np.abs(voice) > 0.02).astype(np.float32), np.ones(win) / win, 'same')
        mus *= 1 - 0.45 * np.clip(env * 3, 0, 1)
        sfx = np.zeros(n, np.float32)
        y = np.arange(int(1.2 * SR)) / SR
        boom = np.sin(2 * np.pi * (55 * y - 12 * y * y)) * np.exp(-y * 3.5) * 0.35
        sfx[:min(n, len(boom))] += boom[:n]
        if self.rw:
            r0, r1 = self.rw[0], self.rw[1]
            prev, ticks = None, []
            for tq in np.arange(r0, r1, 0.002):
                bkt = self.rewind_year(tq) // 10
                if prev is not None and bkt != prev: ticks.append(tq)
                prev = bkt
            ticks.append(r0 + (r1 - r0) * 0.8)
            tm = int(0.04 * SR); ty = np.arange(tm) / SR
            tick = (np.sin(2 * np.pi * 1000 * ty) * 0.5 + np.sin(2 * np.pi * 520 * ty) * 0.5) * np.exp(-ty * 110) * np.minimum(1, ty / 0.004)
            for j, tq in enumerate(ticks):
                st = int(tq * SR); g = 0.022 if j < len(ticks) - 1 else 0.038
                e = max(0, min(tm, n - st)); sfx[st:st + e] += tick[:e] * g
            a0, a1 = int((r0 - 0.3) * SR), min(n, int((r1 + 0.6) * SR))
            mus[a0:a1] *= 1 - 0.8 * np.sin(np.pi * np.linspace(0, 1, a1 - a0))
        mix = voice + mus + sfx
        mix = mix / max(1.0, np.abs(mix).max() / 0.95)
        with wave.open(path, 'w') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((mix * 32767).astype(np.int16).tobytes())

def paste(frame, rgba, x, y, alpha=1.0):
    H, W = frame.shape[:2]; h, w = rgba.shape[:2]; x, y = int(x), int(y)
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0 or alpha <= 0: return
    r = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    a = (r[..., 3:4].astype(np.float32) / 255) * alpha
    dst = frame[y0:y1, x0:x1].astype(np.float32)
    frame[y0:y1, x0:x1] = (dst * (1 - a) + r[..., 2::-1].astype(np.float32) * a).astype(np.uint8)

# ------------------------------------------------------------------ render (parallel by frame ranges)
def _render_part(args):
    ep_path, vo_dir, img_dir, fmt, f0, f1, out = args
    c = Composer(json.load(open(ep_path)), vo_dir, img_dir, fmt)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{c.W}x{c.H}', '-r', str(FPS),
                           '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for f in range(f0, f1): ff.stdin.write(c.frame(f).tobytes())
    ff.stdin.close(); ff.wait()

def render(ep_path, vo_dir, img_dir, out_mp4, fmt='short', workers=None):
    c = Composer(json.load(open(ep_path)), vo_dir, img_dir, fmt)
    workers = workers or max(1, os.cpu_count() or 2)
    tmp = out_mp4 + '.parts'; os.makedirs(tmp, exist_ok=True)
    cuts = [c.nf * i // workers for i in range(workers + 1)]
    jobs = [(ep_path, vo_dir, img_dir, fmt, cuts[i], cuts[i + 1], os.path.join(tmp, f'p{i:02d}.mp4')) for i in range(workers)]
    procs = [subprocess.Popen([sys.executable, os.path.abspath(__file__), '--part', json.dumps(j)]) for j in jobs]
    for p in procs:
        if p.wait() != 0: raise RuntimeError('render worker failed')
    with open(os.path.join(tmp, 'list.txt'), 'w') as f:
        for j in jobs: f.write(f"file '{os.path.abspath(j[-1])}'\n")
    wav = out_mp4 + '.wav'; c.audio(wav)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', os.path.join(tmp, 'list.txt'), '-i', wav,
                    '-c:v', 'copy', '-af', 'loudnorm=I=-15:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '160k', '-shortest',
                    '-movflags', '+faststart', out_mp4], check=True)
    return c.total

def stills(ep_path, vo_dir, img_dir, fmt, times, prefix):
    c = Composer(json.load(open(ep_path)), vo_dir, img_dir, fmt)
    for t in times: cv2.imwrite(f'{prefix}_{t:.1f}.jpg', c.frame(int(t * FPS)), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return c

if __name__ == '__main__':
    if sys.argv[1] == '--part': _render_part(json.loads(sys.argv[2]))
