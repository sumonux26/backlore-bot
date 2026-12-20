"""Cheap gate (no heavy installs): is there anything to do this run? prints work=yes/no for GitHub Actions."""
import datetime as dt, json, os, requests
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SP = os.path.join(ROOT, 'state', 'state.json')
st = json.load(open(SP)) if os.path.exists(SP) else {}
cfg = json.load(open(os.path.join(ROOT, 'config.json')))
now = dt.datetime.now(dt.timezone.utc)
work, why = False, ''

def current_slot():
    for h in sorted(cfg.get('slots_utc', [13, 17]), reverse=True):
        start = now.replace(hour=h, minute=0, second=0, microsecond=0)
        if start > now: start -= dt.timedelta(days=1)
        if now - start < dt.timedelta(hours=cfg.get('slot_hours', 4)): return start.strftime('%Y-%m-%dT%H')

tok = os.environ.get('TG_BOT_TOKEN')
if tok:
    try:
        r = requests.get(f'https://api.telegram.org/bot{tok}/getUpdates', params={'offset': st.get('tg_offset', 0), 'limit': 1, 'timeout': 0}, timeout=30).json()
        if r.get('result'): work, why = True, 'telegram message'
    except Exception as e: work, why = True, f'telegram check failed ({e})'
items = list((st.get('items') or {}).values())
stages = [v.get('stage') for v in items]
if not st.get('paused') and st.get('tg_chat'):
    if any(s in ('need_script', 'make', 'script', 'choose') for s in stages): work, why = True, 'video in progress'
    if cfg.get('post_mode', 'draft') == 'draft':   # finished videos go to the drafts at once; up to per_day new Shorts a day
        if any(s in ('preview', 'approved', 'publish') for s in stages): work, why = True, 'send to drafts'
        bd = (now + dt.timedelta(hours=6)).date()
        made = sum(1 for v in items if v.get('created') and v.get('fmt') != 'long' and v.get('stage') != 'dropped'
                   and (dt.datetime.fromisoformat(v['created']) + dt.timedelta(hours=6)).date() == bd)
        busy = any(v.get('stage') in ('need_script', 'make', 'script', 'choose', 'preview', 'approved', 'publish') and v.get('fmt') != 'long' for v in items)
        wd = cfg.get('long_weekday')
        if wd is not None and bd.weekday() == wd and st.get('last_long_day') != bd.isoformat(): work, why = True, 'weekly long video'
        if not busy and made < cfg.get('per_day', len(cfg.get('slots_utc', [13, 17]))): work, why = True, 'next video'
    else:
        slot = current_slot()
        if slot and slot not in st.get('slots_done', []) and any(s in ('approved', 'publish') for s in stages): work, why = True, 'post time'
        if sum(s in ('need_script', 'make', 'script', 'choose', 'preview', 'approved', 'publish') for s in stages) < cfg.get('queue', 2):
            work, why = True, 'queue needs a new video'
if not st.get('paused') and any((now - dt.datetime.fromisoformat(t['at'])).total_seconds() > 15 * 60 for t in st.get('thumb_todo', [])): work, why = True, 'youtube thumbnail'
if os.environ.get('FORCE') == 'true': work, why = True, 'forced'
print('reason:', why or 'nothing to do')
with open(os.environ.get('GITHUB_OUTPUT', '/dev/null'), 'a') as f: f.write(f"work={'yes' if work else 'no'}\n")
