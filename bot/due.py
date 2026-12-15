"""Cheap gate (no heavy installs): is there anything to do this run? prints work=yes/no for GitHub Actions."""
import datetime as dt, json, os, requests
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
st = json.load(open(os.path.join(ROOT, 'state', 'state.json'))) if os.path.exists(os.path.join(ROOT, 'state', 'state.json')) else {}
cfg = json.load(open(os.path.join(ROOT, 'config.json')))
now = dt.datetime.now(dt.timezone.utc)
def hours_since(iso): return (now - dt.datetime.fromisoformat(iso)).total_seconds() / 3600 if iso else 1e9
work, why = False, ''
tok = os.environ.get('TG_BOT_TOKEN')
if tok:
    try:
        r = requests.get(f'https://api.telegram.org/bot{tok}/getUpdates', params={'offset': st.get('tg_offset', 0), 'limit': 1, 'timeout': 0}, timeout=30).json()
        if r.get('result'): work, why = True, 'telegram message'
    except Exception as e: work, why = True, f'telegram check failed ({e})'
it = (st.get('items') or {}).get(st.get('current') or '')
a, b = cfg.get('post_hours_utc', [13, 21])
if it and it.get('stage') in ('need_script', 'make'): work, why = True, it['stage']
if it and it.get('stage') == 'publish' and a <= now.hour < b: work, why = True, 'publish'
if st.get('tg_chat') and not st.get('paused') and not it and hours_since(st.get('last_post_at')) >= cfg.get('min_hours_between_posts', 32) - cfg.get('prepare_ahead_hours', 12):
    work, why = True, 'time for a new topic'
if os.environ.get('FORCE') == 'true': work, why = True, 'forced'
print('reason:', why or 'nothing to do')
with open(os.environ.get('GITHUB_OUTPUT', '/dev/null'), 'a') as f: f.write(f"work={'yes' if work else 'no'}\n")
