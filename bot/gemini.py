"""Gemini API (free tier only): text generation, optionally grounded with Google Search.
Raises QuotaExhausted when every free model is out of quota, so the pipeline can stop and resume on the next run."""
import os, json, time, base64, re, random
import requests

API = 'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent'
TEXT_MODELS = os.environ.get('GEMINI_TEXT_MODELS', 'gemini-3.8-flash,gemini-3.6-flash,gemini-3.5-flash,gemini-2.5-flash,gemini-3.1-flash-lite,gemini-2.5-flash-lite').split(',')
TTS_MODELS = os.environ.get('GEMINI_TTS_MODELS', 'gemini-3.8-flash-tts,gemini-3.8-flash-lite-tts,gemini-3.1-flash-tts-preview,gemini-2.5-flash-preview-tts').split(',')

class QuotaExhausted(Exception):
    pass

_dead = set()  # models that hit quota / don't exist in this run
_dead_search = set()  # same for Google-Search-grounded calls (separate, small quota; must not block normal calls)

def _key():
    k = os.environ.get('GEMINI_API_KEY')
    if not k: raise RuntimeError('GEMINI_API_KEY missing')
    return k

def _post(model, body, timeout=180, dead=None, patient=True):
    """returns json or raises; marks model dead (in `dead`) on 429/404"""
    dead = _dead if dead is None else dead
    for attempt in range(4):
        try:
            r = requests.post(API.format(m=model), params={'key': _key()}, json=body, timeout=timeout)
        except requests.RequestException as e:
            time.sleep(5 * (attempt + 1)); continue
        if r.status_code == 200:
            return r.json()
        txt = r.text[:400]
        if r.status_code == 429:
            # per-minute limit -> wait a bit; per-day limit -> model dead
            if not patient or 'PerDay' in txt or 'per day' in txt.lower() or 'daily' in txt.lower() or 'limit: 0' in txt or attempt >= 2:
                dead.add(model); raise QuotaExhausted(f'{model}: {txt}')
            time.sleep(35); continue
        if r.status_code in (404, 403) or (r.status_code == 400 and ('not found' in txt.lower() or 'not supported' in txt.lower())):
            dead.add(model); raise LookupError(f'{model}: {r.status_code} {txt}')
        if r.status_code >= 500:
            time.sleep(10 * (attempt + 1)); continue
        raise RuntimeError(f'{model}: {r.status_code} {txt}')
    raise RuntimeError(f'{model}: repeated failures')

def _try_models(models, body_fn, dead=None, patient=True):
    dead = _dead if dead is None else dead
    last = None
    for m in models:
        m = m.strip()
        if not m or m in dead: continue
        try:
            return m, _post(m, body_fn(m), dead=dead, patient=patient)
        except (QuotaExhausted, LookupError) as e:
            last = e; continue
    raise QuotaExhausted(f'all models exhausted: {last}')


def generate(prompt, search=False, json_out=False, temperature=0.9):
    """returns (text, model). With search=True the answer is grounded in Google Search results."""
    def body(m):
        b = {'contents': [{'role': 'user', 'parts': [{'text': prompt}]}], 'generationConfig': {'temperature': temperature}}
        if search: b['tools'] = [{'google_search': {}}]
        elif json_out: b['generationConfig']['responseMimeType'] = 'application/json'
        return b
    if search: m, js = _try_models(TEXT_MODELS[:2], body, dead=_dead_search, patient=False)  # quick try; fall back fast
    else: m, js = _try_models(TEXT_MODELS, body)
    txt = ''.join(p.get('text', '') for p in js['candidates'][0]['content']['parts'])
    return txt, m

def parse_json(txt):
    """pull the first JSON object/array out of a model answer"""
    t = re.sub(r'^```(?:json)?\s*|```\s*$', '', txt.strip(), flags=re.M)
    try: return json.loads(t)
    except Exception: pass
    a = min([i for i in (t.find('{'), t.find('[')) if i >= 0] or [0])
    b = max(t.rfind('}'), t.rfind(']'))
    return json.loads(t[a:b + 1])
