"""Scene pictures: Cloudflare Workers AI (FLUX.1 schnell, free daily quota).
FLUX returns square pictures, so we fill the frame by cropping around the centre and upscaling cleanly.
If the free quota is used up we raise QuotaExhausted and the bot simply continues on the next run."""
import base64, os, time
import numpy as np, cv2, requests

MODEL = os.environ.get('CF_IMAGE_MODEL', '@cf/black-forest-labs/flux-1-schnell')

class QuotaExhausted(Exception):
    pass

def enabled():
    return bool(os.environ.get('CF_ACCOUNT_ID') and os.environ.get('CF_API_TOKEN'))

def generate(prompt, seed=None):
    url = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/{MODEL}"
    body = {'prompt': prompt[:2000], 'steps': 8}  # this model accepts only prompt + steps (no seed)
    for attempt in range(4):
        try:
            r = requests.post(url, headers={'Authorization': f"Bearer {os.environ['CF_API_TOKEN']}"}, json=body, timeout=120)
        except requests.RequestException:
            time.sleep(5 * (attempt + 1)); continue
        if r.status_code == 200:
            js = r.json(); img = (js.get('result') or {}).get('image')
            if img: return base64.b64decode(img)
            raise RuntimeError('no image in answer: ' + r.text[:200])
        if r.status_code == 429 or 'neurons' in r.text.lower() or 'quota' in r.text.lower():
            raise QuotaExhausted(r.text[:200])
        if r.status_code >= 500: time.sleep(8 * (attempt + 1)); continue
        raise RuntimeError(f'cloudflare {r.status_code}: {r.text[:300]}')
    raise RuntimeError('cloudflare: repeated failures')

def fit(jpg_bytes, out_path, fmt='short'):
    """crop to 9:16 (short) or 16:9 (long) around the centre, upscale with light sharpening, save JPEG"""
    a = cv2.imdecode(np.frombuffer(jpg_bytes, np.uint8), cv2.IMREAD_COLOR)
    h, w = a.shape[:2]
    tw, th = (1080, 1920) if fmt == 'short' else (1920, 1080)
    r = tw / th
    if w / h > r: cw, ch = int(h * r), h
    else: cw, ch = w, int(w / r)
    x0, y0 = (w - cw) // 2, (h - ch) // 2
    a = a[y0:y0 + ch, x0:x0 + cw]
    a = cv2.resize(a, (tw, th), interpolation=cv2.INTER_LANCZOS4)
    bl = cv2.GaussianBlur(a, (0, 0), 1.6); a = cv2.addWeighted(a, 1.4, bl, -0.4, 0)
    cv2.imwrite(out_path, a, [cv2.IMWRITE_JPEG_QUALITY, 90])

def make_all(prompts, img_dir, fmt='short', seed_base=0):
    """prompts: {'s1': '...'} -> img_dir/s1.jpg ... ; skips pictures that already exist (resumable)"""
    os.makedirs(img_dir, exist_ok=True)
    extra = ', vertical composition, subject in the centre' if fmt == 'short' else ', wide cinematic composition'
    for i, (key, p) in enumerate(prompts.items()):
        out = os.path.join(img_dir, key + '.jpg')
        if os.path.exists(out): continue
        fit(generate(p + extra, seed=seed_base + i), out, fmt)
