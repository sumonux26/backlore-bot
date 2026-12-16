"""Free offline narration with Kokoro (ONNX). Model files are downloaded once from GitHub releases and cached."""
import os, re, urllib.request
import numpy as np, soundfile as sf

MODEL_DIR = os.environ.get('KOKORO_DIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.kokoro'))
URLS = {'kokoro.onnx': 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx',
        'voices.bin': 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin'}
VOICE = os.environ.get('BACKLORE_VOICE', 'af_heart')  # default; each video passes its own voice
SR = 24000
_k = None

def _engine():
    global _k
    if _k is None:
        os.makedirs(MODEL_DIR, exist_ok=True)
        for name, url in URLS.items():
            p = os.path.join(MODEL_DIR, name)
            if not os.path.exists(p) or os.path.getsize(p) < 1_000_000:
                urllib.request.urlretrieve(url, p)
        from kokoro_onnx import Kokoro
        _k = Kokoro(os.path.join(MODEL_DIR, 'kokoro.onnx'), os.path.join(MODEL_DIR, 'voices.bin'))
    return _k

def _say(text, speed, v=None):
    v = v or VOICE
    s, sr = _engine().create(text, voice=v, speed=speed, lang='en-us' if v[0] == 'a' else 'en-gb')
    assert sr == SR
    a = np.abs(s); idx = np.where(a > 0.01)[0]
    return s[max(0, idx[0] - 300):idx[-1] + 600] if len(idx) else s

def synth(lines, out_dir, v=None):
    """one wav per line. The hook is read fast and punchy from the very first word (viewers decide in 1-2 seconds)."""
    os.makedirs(out_dir, exist_ok=True)
    for i, l in enumerate(lines):
        t = l['t']
        if i == 0:
            parts = [p for p in re.split(r'(?<=[.!?])\s+', t) if p.strip()]
            if len(parts) >= 2:
                a = _say(parts[0], 1.08, v); b = _say(' '.join(parts[1:]), 1.12, v)
                s = np.concatenate([a, np.zeros(int(0.08 * SR), np.float32), b])
            else:
                s = _say(t, 1.08, v)
        elif l.get('rewind'):
            s = _say(t, 1.15, v)
        else:
            s = _say(t, 1.04, v)
        sf.write(os.path.join(out_dir, f'{i:02d}.wav'), s.astype(np.float32), SR, subtype='PCM_16')
