"""Synth sound design for the cartoon investigation Shorts: groove, stings and foley, all generated (no samples)."""
import numpy as np, soundfile as sf

SR = 44100

def ks(freq, dur, decay=0.996, bright=0.5, seed=0):
    """Karplus-Strong plucked string"""
    n = int(dur * SR); N = max(2, int(SR / freq))
    rng = np.random.default_rng(seed)
    out = np.zeros(n, np.float32); buf = rng.uniform(-1, 1, N).astype(np.float32)
    buf = np.convolve(buf, np.ones(3) / 3, 'same') * (0.5 + bright)
    pos = 0
    while pos < n:
        m = min(N, n - pos); out[pos:pos + m] = buf[:m]
        nb = np.empty_like(buf); nb[:-1] = 0.5 * (buf[:-1] + buf[1:]); nb[-1] = 0.5 * (buf[-1] + buf[0])
        buf = nb * decay; pos += N
    return out

def lp(x, k):
    """one-pole lowpass, k in (0,1]: smaller = darker; an array k sweeps the cutoff (crossfaded)"""
    if np.ndim(k):
        k = np.asarray(k, np.float32); lo, hi = float(k.min()), float(k.max())
        if hi - lo < 1e-4: return lp(x, lo)
        m = (k - lo) / (hi - lo); return (lp(x, lo) * (1 - m) + lp(x, hi) * m).astype(np.float32)
    y = np.empty_like(x); acc = 0.0
    # vectorised enough via cumulative filter in blocks
    a = k; b = 1 - k
    from scipy.signal import lfilter
    return lfilter([a], [1, -b], x).astype(np.float32)

def hp(x, k=0.05):
    return (x - lp(x, k)).astype(np.float32)

def env_adsr(n, a=0.005, d=0.1, s=0.6, r=0.1):
    t = np.arange(n) / SR; L = n / SR
    e = np.where(t < a, t / a, np.where(t < a + d, 1 - (1 - s) * (t - a) / d, s))
    e *= np.clip((L - t) / r, 0, 1)
    return e.astype(np.float32)

def saw(f, n, ph=0.0):
    t = np.arange(n) / SR
    return (2 * ((f * t + ph) % 1) - 1).astype(np.float32)

def noise(n, seed=0): return np.random.default_rng(seed).normal(0, 1, n).astype(np.float32)

def reverb(x, secs=1.4, mix=0.25, seed=9):
    n = int(secs * SR); t = np.arange(n) / SR
    ir = noise(n, seed) * np.exp(-t * 4.2); ir = lp(ir, 0.35); ir /= np.sqrt((ir ** 2).sum())
    L = len(x) + n; F = 1 << (L - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, F) * np.fft.rfft(ir, F), F)[:len(x)].astype(np.float32)
    return x * (1 - mix) + wet * mix * 3

class Mixer:
    def __init__(self, T):
        self.n = int(T * SR); self.mus = np.zeros(self.n, np.float32); self.fx = np.zeros(self.n, np.float32); self.T = T

    def put(self, bus, t0, sig, gain=1.0):
        s0 = int(t0 * SR)
        if s0 >= self.n or s0 + len(sig) <= 0: return
        if s0 < 0: sig = sig[-s0:]; s0 = 0
        m = min(len(sig), self.n - s0); bus[s0:s0 + m] += sig[:m] * gain

    # ---------------- music ----------------
    def groove(self, t0, t1, bpm=112, chords=None, level=1.0, hats=2, drums=True, bass=True, pizz=True, seed=0):
        beat = 60 / bpm
        chords = chords or [(146.83, 174.61, 220.0), (116.54, 146.83, 174.61), (98.0, 116.54, 146.83), (110.0, 138.59, 164.81)]
        motif = [0, 2, 1, 2, 0, 3, 2, 1]   # chord-tone indices for the sneaky pizzicato line
        b = 0; t = t0
        while t < t1 - 0.05:
            ch = chords[(b // 8) % len(chords)]
            if drums:
                if b % 4 == 0 or (b % 8 == 6):
                    n = int(0.25 * SR); q = np.arange(n) / SR
                    self.put(self.mus, t, np.sin(2 * np.pi * (55 + 90 * np.exp(-q * 30)) * q) * np.exp(-q * 14) * 0.5 * level)
                if b % 4 == 2:
                    n = int(0.18 * SR); q = np.arange(n) / SR
                    sn = hp(noise(n, b), 0.25) * np.exp(-q * 22) * 0.22 + np.sin(2 * np.pi * 190 * q) * np.exp(-q * 30) * 0.15
                    self.put(self.mus, t, sn * level)
                for h in range(hats):
                    n = int(0.04 * SR); q = np.arange(n) / SR
                    self.put(self.mus, t + h * beat / hats + (0.03 if h % 2 else 0), hp(noise(n, b * 7 + h), 0.6) * np.exp(-q * 90) * 0.07 * level)
            if bass and b % 2 == 0:
                f = ch[0] / 2 * (1.5 if b % 8 == 6 else 1)
                self.put(self.mus, t, lp(ks(f, beat * 1.9, 0.995, 0.3, b), 0.3) * 0.55 * level)
            if pizz and b % 2 == 1:
                f = ch[motif[(b // 2) % 8] % 3] * 2
                self.put(self.mus, t, ks(f, 0.5, 0.99, 0.8, b + 99) * 0.22 * level)
            if b % 8 == 0:   # soft pad under each chord
                n = int(beat * 8 * SR); e = env_adsr(n, 0.4, 0.5, 0.7, 0.8)
                pad = sum(lp(saw(f, n) + saw(f * 1.006, n, 0.3), 0.04) for f in ch) * e * 0.06 * level
                self.put(self.mus, t, pad)
            b += 1; t = t0 + b * beat

    def sting(self, t0, kind):
        if kind == 'dundun':   # three heavy low hits
            for k, (f, d) in enumerate(((73.4, 0.35), (69.3, 0.35), (55.0, 1.4))):
                n = int(d * SR); e = env_adsr(n, 0.01, 0.2, 0.7, 0.3)
                s = sum(lp(saw(f * m, n), 0.08) for m in (1, 2, 3.01)) * e * 0.28
                self.put(self.mus, t0 + k * 0.38, s)
                self.put(self.mus, t0 + k * 0.38, np.sin(2 * np.pi * (45 + 60 * np.exp(-np.arange(int(0.4 * SR)) / SR * 20)) * np.arange(int(0.4 * SR)) / SR) * np.exp(-np.arange(int(0.4 * SR)) / SR * 8) * 0.5)
        elif kind == 'sadbone':   # wah wah wah waaah
            for k, f in enumerate((233.1, 220.0, 207.7, 196.0)):
                d = 0.38 if k < 3 else 1.3; n = int(d * SR); q = np.arange(n) / SR
                vib = 1 + (0.02 * np.sin(2 * np.pi * 6 * q) if k == 3 else 0)
                ph = np.cumsum(f * vib) / SR; s = 2 * (ph % 1) - 1
                m_ = (np.sin(np.pi * np.clip(q / d, 0, 1)) ** 2).astype(np.float32); s = s.astype(np.float32); wah = lp(s, 0.04) * (1 - m_) + lp(s, 0.22) * m_
                self.put(self.mus, t0 + k * 0.42, wah * env_adsr(n, 0.03, 0.1, 0.8, 0.15) * 0.55)
        elif kind == 'hit':
            n = int(1.2 * SR); q = np.arange(n) / SR
            s = (lp(noise(n, 4), 0.2) * np.exp(-q * 5) * 0.4 + np.sin(2 * np.pi * 50 * q) * np.exp(-q * 4) * 0.6)
            self.put(self.mus, t0, s)
        elif kind == 'mystery':   # music box over a dark pad
            notes = [587.3, 698.5, 880.0, 830.6, 698.5, 587.3, 659.3, 554.4]
            for k, f in enumerate(notes):
                n = int(1.2 * SR); q = np.arange(n) / SR
                self.put(self.mus, t0 + k * 0.42, (np.sin(2 * np.pi * f * q) + 0.3 * np.sin(2 * np.pi * f * 3 * q)) * np.exp(-q * 3.5) * 0.12)
            n = int(5 * SR); self.put(self.mus, t0, sum(lp(saw(f, n), 0.03) for f in (73.4, 110.0, 174.6)) * env_adsr(n, 1, 1, 0.7, 1.5) * 0.08)

    # ---------------- foley ----------------
    def sfx(self, t0, kind, g=1.0):
        P = lambda s, gg=1.0: self.put(self.fx, t0, s, gg * g)
        def tq(d): n = int(d * SR); return n, np.arange(n) / SR
        if kind == 'whoosh':
            n, q = tq(0.45); s = noise(n, int(t0 * 100))
            s = lp(s, 0.05 + 0.4 * np.sin(np.pi * q / 0.45)) * np.sin(np.pi * q / 0.45) ** 2; P(s, 0.9)
        elif kind == 'pop':
            n, q = tq(0.12); P(np.sin(2 * np.pi * (300 + 1400 * q) * q) * np.exp(-q * 35), 0.35)
        elif kind == 'boing':
            n, q = tq(0.8); f = 180 + 120 * np.sin(2 * np.pi * 11 * q) * np.exp(-q * 4)
            P(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-q * 4), 0.45)
            n, q = tq(0.08); P(hp(noise(n, 3), 0.3) * np.exp(-q * 60), 0.5)
        elif kind == 'whistle':
            n, q = tq(0.75); f = 2200 - 1500 * (q / 0.75); P(np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.12 * np.clip(q * 8, 0, 1))
        elif kind == 'twinkle':
            for k, f in enumerate((2637, 3136, 3951, 3520)):
                n, q = tq(0.35); self.put(self.fx, t0 + k * 0.07, np.sin(2 * np.pi * f * q) * np.exp(-q * 12) * 0.07 * g)
        elif kind == 'clank':
            n, q = tq(0.25); s = sum(np.sin(2 * np.pi * f * q) * a for f, a in ((420, 0.5), (1131, 0.35), (2349, 0.2))) * np.exp(-q * 22)
            P(s, 0.35); n, q = tq(0.03); P(hp(noise(n, 8), 0.4) * np.exp(-q * 100), 0.3)
        elif kind == 'clink':
            n, q = tq(0.3); P(sum(np.sin(2 * np.pi * f * q) for f in (3200, 4520, 5890)) * np.exp(-q * 18) * 0.06)
        elif kind == 'step':
            n, q = tq(0.09); P(np.sin(2 * np.pi * 90 * q) * np.exp(-q * 45) * 0.35 + hp(noise(n, int(t0 * 50)), 0.5) * np.exp(-q * 70) * 0.06)
        elif kind == 'engine':
            n, q = tq(3.0); dop = 1 + 0.25 * np.tanh((1.4 - q) * 3)   # higher as it comes, lower as it leaves
            f = 55 * dop * (1 + 0.1 * np.sin(2 * np.pi * 3 * q)); ph = np.cumsum(f) / SR
            s = lp((2 * (ph % 1) - 1).astype(np.float32), 0.12) + lp(noise(n, 5), 0.05) * 0.6
            P(s * np.exp(-((q - 1.4) ** 2) / 0.6) * 0.35)
        elif kind == 'screech':
            n, q = tq(0.6); s = noise(n, 6); s = hp(lp(s, 0.6), 0.35) * np.sin(2 * np.pi * 7 * q) ** 2
            P(s * np.exp(-q * 2.5) * 0.12)
        elif kind == 'rustle':
            n, q = tq(0.6); s = hp(noise(n, 11), 0.2) * (0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 13 * q))) * np.exp(-q * 4); P(s * 0.12)
            n2, q2 = tq(0.3); P(np.sin(2 * np.pi * (80 - 30 * q2) * q2) * np.exp(-q2 * 12) * 0.4)
        elif kind == 'paper':
            n, q = tq(0.3); P(hp(noise(n, 12), 0.45) * (np.abs(np.sin(2 * np.pi * 25 * q)) ** 3) * np.exp(-q * 6) * 0.15)
        elif kind == 'clunk':
            n, q = tq(0.15); P(np.sin(2 * np.pi * 240 * q) * np.exp(-q * 40) * 0.3 + hp(noise(n, 13), 0.3) * np.exp(-q * 60) * 0.1)
        elif kind == 'tada':
            for k, f in enumerate((523.3, 659.3, 784.0, 1046.5)):
                n, q = tq(0.6 if k == 3 else 0.15); self.put(self.fx, t0 + k * 0.09, (saw(f, n) * 0.3 + np.sin(2 * np.pi * f * q)) * env_adsr(n, 0.005, 0.05, 0.6, 0.1) * 0.08 * g)
        elif kind == 'flies':
            n, q = tq(3.0); f = 200 + 25 * np.sin(2 * np.pi * 1.7 * q) + 15 * np.sin(2 * np.pi * 3.1 * q)
            s = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)).astype(np.float32); s = lp(s, 0.15)
            P(s * (0.5 + 0.5 * np.sin(2 * np.pi * 0.8 * q)) * np.clip(q * 3, 0, 1) * np.clip((3 - q) * 2, 0, 1) * 0.05)
        elif kind == 'gasp':
            n, q = tq(0.4); P(lp(noise(n, 14), 0.2) * np.sin(np.pi * q / 0.4) * 0.15)
        elif kind == 'scan':
            n, q = tq(1.0); P(np.sin(2 * np.pi * np.cumsum(600 + 900 * q) / SR) * 0.05 * (np.sin(2 * np.pi * 12 * q) > 0))
        elif kind == 'ding':
            for k in range(2):
                n, q = tq(0.6); self.put(self.fx, t0 + k * 0.16, (np.sin(2 * np.pi * 1318.5 * q) + 0.4 * np.sin(2 * np.pi * 2637 * q)) * np.exp(-q * 6) * 0.12 * g)
        elif kind == 'stamp':
            n, q = tq(0.3); P(np.sin(2 * np.pi * 85 * q) * np.exp(-q * 18) * 0.6 + lp(noise(n, 15), 0.3) * np.exp(-q * 30) * 0.3)
        elif kind == 'bars':
            n, q = tq(1.6); s = sum(np.sin(2 * np.pi * f * q) * a for f, a in ((110, 0.6), (277, 0.4), (431, 0.3), (698, 0.2))) * np.exp(-q * 3)
            P(s * 0.35); n, q = tq(0.1); P(lp(noise(n, 16), 0.3) * np.exp(-q * 40) * 0.6)
        elif kind == 'creak':
            n, q = tq(0.8); f = 180 + 120 * q + 20 * noise(n, 17) * 0.1
            P(lp(np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)).astype(np.float32), 0.2) * np.sin(np.pi * q / 0.8) * 0.06)
        elif kind == 'shimmer':
            for k in range(8):
                n, q = tq(0.5); f = 1760 * 2 ** (k / 6)
                self.put(self.fx, t0 + k * 0.05, np.sin(2 * np.pi * f * q) * np.exp(-q * 8) * 0.04 * g)
        elif kind == 'thud':
            n, q = tq(0.5); P(np.sin(2 * np.pi * (70 - 30 * q) * q) * np.exp(-q * 9) * 0.6)

    def master(self, vo_tracks, path):
        n = self.n; vo = np.zeros(n, np.float32)
        for t0, a, sr in vo_tracks:
            if sr != SR: a = np.interp(np.arange(0, len(a), sr / SR), np.arange(len(a)), a).astype(np.float32)
            self.put(vo, t0, a)
        vo = hp(vo, 0.012); vo = vo + 0.15 * (vo - lp(vo, 0.25))   # a little presence
        envv = np.convolve(np.abs(vo), np.ones(2200) / 2200, 'same'); duck = 1 - 0.78 * np.clip(envv * 16, 0, 1)
        mus = reverb(self.mus, 1.2, 0.18) * duck; fx = reverb(self.fx, 0.9, 0.15)
        mix = vo * 1.25 + mus * 0.26 + fx * 0.5; self.dbg = (vo * 1.25, mus * 0.26 + fx * 0.5)
        tt = np.arange(n) / SR; mix *= np.clip(tt / 0.05, 0, 1) * np.clip((self.T - tt) / 0.8, 0, 1)
        rms = np.sqrt(np.mean(mix ** 2)) + 1e-9; mix *= 0.12 / rms          # about -18 dBFS RMS before the limiter
        pk = np.max(np.abs(mix)) + 1e-9; mix = np.tanh(mix * 1.2 / min(pk, 1.2)) / np.tanh(1.2) * 0.89
        sf.write(path, mix.astype(np.float32), SR, subtype='PCM_16')
