"""Professor Owl bot (the old Backlore bot): a new IQ test every run of the day (bot/iqshow.py: 3 famous brain tests, male voice) -> YouTube (private) + Facebook (scheduled).
The old Backlore story pipeline (Gemini script + Cloudflare pictures) is still here but no longer used for new videos.
Runs on GitHub Actions; every run reads new Telegram messages/buttons, moves the current video one or more steps forward,
saves progress in state/ and exits. Quotas running out (Gemini, Cloudflare) just pause the work until a later run."""
import datetime as dt, json, os, random, re, shutil, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gemini, script, voice, images, compose, telegram as tg, upload, iqshow

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
STATE = os.path.join(ROOT, 'state', 'state.json')
WORK = os.path.join(ROOT, 'work')
CFG = json.load(open(os.path.join(ROOT, 'config.json')))
TOPICS = json.load(open(os.path.join(ROOT, 'topics.json')))

def publish_hold_days(): return int(os.environ.get('FB_HOLD_DAYS', '10'))

def fb_resched_drafts(st):
    """one time: Facebook drafts made before the 10-day rule become scheduled posts, 3 hours apart"""
    if not DRAFT or st.get('fb_resched_done'): return
    old = [p for p in st.get('posted', []) if p.get('facebook') and p.get('at', '') >= '2026-12-19T11:05']
    base = int(now().timestamp()) + publish_hold_days() * 86400; ok, bad = [], []
    for k, p in enumerate(old):
        err = upload.fb_schedule(p['facebook'], base + k * 3 * 3600)
        (bad if err else ok).append(p.get('title', '')[:45] + (f' -> {err[:120]}' if err else ''))
    st['fb_resched_done'] = True
    if old: say(st, f"📅 Facebook drafts -> scheduled ({len(ok)}/{len(old)}), from " + dt.datetime.utcfromtimestamp(base).strftime('%d %b') + ", 3h apart. App: Content → Reels → Scheduled → Publish now" + ('\n⚠️ failed:\n' + '\n'.join(bad) if bad else ''))

def now(): return dt.datetime.now(dt.timezone.utc)
DRAFT = CFG.get('post_mode', 'draft') == 'draft'   # draft: every finished video goes straight to YouTube (private) and Facebook (draft); the owner publishes by hand
def bd_day(iso): return (dt.datetime.fromisoformat(iso) + dt.timedelta(hours=6)).date()
def shorts_today(st): return sum(1 for v in st['items'].values() if v.get('created') and v.get('fmt') != 'long' and v['stage'] != 'dropped' and bd_day(v['created']) == (now() + dt.timedelta(hours=6)).date())
def log(*a): print(now().strftime('%H:%M:%S'), *a, flush=True)

def load():
    if os.path.exists(STATE): return json.load(open(STATE))
    return {'tg_chat': None, 'tg_offset': 0, 'items': {}, 'current': None, 'used_topics': [], 'posted': [], 'paused': False}

def save(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(st, open(STATE, 'w'), indent=1, ensure_ascii=False)

def say(st, text, rows=None):
    if st.get('tg_chat'):
        try: return tg.send_long(st['tg_chat'], text, rows)
        except Exception as e: log('telegram send failed:', str(e)[:200])

def hours_since(iso):
    return (now() - dt.datetime.fromisoformat(iso)).total_seconds() / 3600 if iso else 1e9

# ------------------------------------------------------------------ schedule: fixed daily slots, a small queue of ready videos
ACTIVE = ('need_script', 'make')                   # being produced
WAITING = ('preview', 'approved', 'publish')       # made; waiting for the owner or for a slot
OPEN = ACTIVE + WAITING + ('script', 'choose')

def slots(): return CFG.get('slots_utc', [13, 17])

def current_slot():
    """the slot key we are inside right now (e.g. '2026-12-16T13'), or None. A slot stays open for `slot_hours`."""
    n = now(); span = CFG.get('slot_hours', 4)
    for h in sorted(slots(), reverse=True):
        start = n.replace(hour=h, minute=0, second=0, microsecond=0)
        if start > n: start -= dt.timedelta(days=1)
        if n - start < dt.timedelta(hours=span): return start.strftime('%Y-%m-%dT%H')
    return None

def next_slot_text():
    n = now(); best = None
    for h in slots():
        t = n.replace(hour=h, minute=0, second=0, microsecond=0)
        if t <= n: t += dt.timedelta(days=1)
        best = t if best is None or t < best else best
    bd = best + dt.timedelta(hours=6)
    return bd.strftime('%-I:%M %p') + ' Bangladesh time'

def open_items(st, stages=OPEN):
    return sorted([k for k, v in st['items'].items() if v['stage'] in stages])

def is_long(st, k): return st['items'][k].get('fmt') == 'long'

def want_long(st):
    if any(v.get('fmt') == 'long' and v['stage'] in OPEN for v in st['items'].values()): return False   # one long video at a time
    return CFG.get('long_every_days') and hours_since(st.get('last_long_at')) > CFG['long_every_days'] * 24 and len(st['posted']) >= CFG.get('long_after_shorts', 4)

def due_new_item(st):
    """a long video is made in the background (its pictures can take days of free quota); it never blocks the Shorts"""
    if st['paused'] or [k for k in open_items(st, ACTIVE + ('script', 'choose')) if not is_long(st, k)]: return False
    if DRAFT: return not [k for k in open_items(st) if not is_long(st, k)] and shorts_today(st) < CFG.get('per_day', len(CFG.get('slots_utc', [13, 17])))
    return len([k for k in open_items(st) if not is_long(st, k)]) < CFG.get('queue', 2)

def pick_topic(st, user_topic=None):
    """the next Professor Owl IQ test (the old story topics are no longer used)"""
    n = st.get('iq_n', 0) + 1; st['iq_n'] = n
    iid = now().strftime('%Y%m%d%H%M%S')
    st['items'][iid] = {'stage': 'make', 'iq': True, 'n': n, 'seed': random.randrange(10 ** 9), 'topic': f'IQ Test #{n}', 'kind': 'iq', 'fmt': 'short',
                        'created': now().isoformat(), 'voice': iqshow.VOICE}
    log('new IQ test', n); return iid

UPL = upload
# ------------------------------------------------------------------ YouTube thumbnails: set a while after upload (a Short takes it only once YouTube has processed it)
def queue_thumb(st, iid, vid, thumb, title=''):
    if not (vid and thumb and os.path.exists(thumb)): return
    jpg = os.path.splitext(thumb)[0] + '_yt.jpg'
    try:
        __import__('subprocess').run(['ffmpeg', '-v', 'error', '-y', '-i', thumb, '-q:v', '2', jpg], check=True)
        url = UPL.public_url(jpg, f'th_{iid}.jpg')
    except Exception as e: log('thumbnail store failed:', str(e)[:200]); return
    st.setdefault('thumb_todo', []).append({'vid': vid, 'url': url, 'at': now().isoformat(), 'tries': 0, 'title': title[:60]})

def do_thumbs(st):
    if not st.get('thumb_todo') or not UPL.yt_enabled(): return
    left = []
    for t in st['thumb_todo']:
        if (now() - dt.datetime.fromisoformat(t['at'])).total_seconds() < 15 * 60: left.append(t); continue
        err = ''
        try:
            r = UPL.requests.get(t['url'], timeout=60)
            if r.status_code != 200: err = f'thumbnail file {r.status_code}'
            else:
                os.makedirs(WORK, exist_ok=True); p = os.path.join(WORK, f"th_{t['vid']}.jpg"); open(p, 'wb').write(r.content)
                err = UPL.yt_set_thumb(t['vid'], p)
        except Exception as e: err = str(e)[:300]
        if not err: log('thumbnail set', t['vid']); continue
        t['tries'] += 1; t['err'] = err; t['at'] = now().isoformat(); log('thumbnail failed', t['vid'], err)
        if t['tries'] >= 5: say(st, f"⚠️ YouTube thumbnail not set: {t.get('title', '')}\n{err[:300]}"); continue
        left.append(t)
    st['thumb_todo'] = left

def want_long_iq(st):
    """the weekly long IQ test: one on the configured Bangladesh weekday (6 = Sunday)"""
    wd = CFG.get('long_weekday')
    if wd is None or st['paused']: return False
    if any(v.get('fmt') == 'long' and v['stage'] in OPEN for v in st['items'].values()): return False
    bd = (now() + dt.timedelta(hours=6)).date()
    return bd.weekday() == wd and st.get('last_long_day') != bd.isoformat()

def pick_long(st):
    n = st.get('iq_long_n', 0) + 1; st['iq_long_n'] = n; st['last_long_day'] = (now() + dt.timedelta(hours=6)).date().isoformat()
    iid = now().strftime('%Y%m%d%H%M%S') + 'L'
    st['items'][iid] = {'stage': 'make', 'iq': True, 'long': True, 'n': n, 'seed': random.randrange(10 ** 9), 'topic': f'Big IQ Test #{n}', 'kind': 'iq',
                        'fmt': 'long', 'created': now().isoformat(), 'voice': iqshow.VOICE}
    log('new long IQ test', n); return iid

def pick_story_topic(st, user_topic=None):
    """(old Backlore flow) choose the next topic automatically (mix of places and tech) and start writing it"""
    if user_topic: idea = {'topic': user_topic, 'kind': 'place', 'id': 'u-' + re.sub(r'\W+', '-', user_topic.lower())[:40]}
    else:
        used = set(st['used_topics'])
        n_tech = sum(1 for p in st['posted'] if p.get('kind') == 'tech')
        want_tech = len(st['posted']) and n_tech / max(1, len(st['posted'])) < CFG.get('tech_share', 0.22)
        pool = [t for t in TOPICS if t['id'] not in used]
        tech = [t for t in pool if t['kind'] == 'tech']; place = [t for t in pool if t['kind'] != 'tech']
        random.shuffle(tech); random.shuffle(place)
        cand = (tech + place) if want_tech else (place + tech)
        if cand: idea = {'topic': cand[0]['topic'], 'kind': cand[0]['kind'], 'id': cand[0]['id']}
        else:
            recent = [p['topic'] for p in st['posted']] + [t['topic'] for t in TOPICS] + [v.get('topic', '') for v in st['items'].values()]
            try: ideas = script.topic_ideas(recent, n=3)
            except gemini.QuotaExhausted: log('gemini quota: topic ideas later'); return
            ideas = [i for i in ideas if i['topic'] not in recent]
            if not ideas: return
            if want_tech: ideas.sort(key=lambda i: i.get('kind') != 'tech')
            i = ideas[0]; idea = {'topic': i['topic'], 'kind': i.get('kind', 'place'), 'id': 'g' + re.sub(r'\W+', '-', i['topic'].lower())[:40]}
    voices = CFG.get('voices', ['af_heart', 'am_michael'])
    st['voice_turn'] = st.get('voice_turn', -1) + 1
    iid = now().strftime('%Y%m%d%H%M%S')
    st['items'][iid] = {'stage': 'need_script', 'topic': idea['topic'], 'kind': idea.get('kind', 'place'),
                        'fmt': 'long' if want_long(st) else 'short', 'created': now().isoformat(),
                        'voice': voices[st['voice_turn'] % len(voices)]}
    st['used_topics'].append(idea['id'])
    log('new topic:', idea['topic'])
    return iid

# ------------------------------------------------------------------ steps
def make_script(st, iid, notes=None):
    it = st['items'][iid]
    try:
        sc, model = script.write(it['topic'], it['fmt'], notes=notes, previous=it.get('script'))
    except gemini.QuotaExhausted:
        log('gemini quota: script later'); it['stage'] = 'need_script'; return
    except Exception as e:
        log('script failed:', str(e)[:300]); it['stage'] = 'need_script'; it['script_fail'] = it.get('script_fail', 0) + 1
        if it['script_fail'] >= 3:
            it['stage'] = 'dropped'; say(st, f"⚠️ Couldn't write a good script for \"{it['topic']}\", skipped it and picking another topic.")
        return
    it.update(script=sc, stage='make', script_model=model)   # script goes straight on; the owner judges the finished video
    for d in ('vo', 'img'):  # a new script means new voice and pictures
        shutil.rmtree(os.path.join(WORK, iid, d), ignore_errors=True)

def make_iq_long(st, iid):
    import iqlong
    it = st['items'][iid]; d = os.path.join(WORK, iid)
    covers = [v.get('thumb_look') for _, v in sorted(st['items'].items()) if v.get('long') and v.get('thumb_look') and v is not it][-2:]
    log('long IQ test', it['n']); ep = iqlong.make(d, it['n'], it['seed'], covers); it['thumb_look'] = ep.get('thumb_look')
    out = os.path.join(d, 'video.mp4')
    it.update(script={'title': ep['title'], 'description': ep['description'], 'tags': ep['tags'], 'sources': [], 'lines': ep['lines']},
              stage='approved' if DRAFT else 'preview', video=out, thumb=os.path.join(d, 'thumb.jpg'), duration=round(ep['seconds'], 1),
              games=[g['type'] for lv in ep['levels'] for g in lv])
    try: it['video_url'] = upload.public_url(out, f'bl_{iid}.mp4')
    except Exception as e: log('could not store video:', str(e)[:200])
    if not DRAFT:
        say(st, f"🦉 Long video ready: {ep['title']} ({int(ep['seconds'] // 60)} min)" + (f"\n{it['video_url']}" if it.get('video_url') else ''),
            [[('🚀 Post', f'post:{iid}'), ('🗑 Drop', f'drop:{iid}')]])

def make_iq(st, iid):
    if st['items'][iid].get('long'): return make_iq_long(st, iid)
    it = st['items'][iid]; d = os.path.join(WORK, iid)
    recent = {tuple(m) for m in st.get('iq_recent', [])[-8:]}
    covers = [v.get('thumb_look') for _, v in sorted(st['items'].items()) if v.get('iq') and not v.get('long') and v.get('thumb_look') and v is not it][-2:]
    log('IQ test', it['n']); ep = iqshow.make(d, it['n'], it['seed'], recent, covers); it['thumb_look'] = ep.get('thumb_look')
    st['iq_recent'] = (st.get('iq_recent', []) + [ep['mix']])[-12:]
    out = os.path.join(d, 'video.mp4')
    it.update(script={'title': ep['title'], 'description': ep['description'], 'tags': ep['tags'], 'sources': [], 'lines': ep['lines']},
              stage='approved' if DRAFT else 'preview', video=out, thumb=os.path.join(d, 'thumb.png'), duration=round(ep['seconds'], 1), games=[g['type'] for g in ep['games']])
    try: it['video_url'] = upload.public_url(out, f'bl_{iid}.mp4')
    except Exception as e: log('could not store video:', str(e)[:200])
    if not DRAFT:
        try: it['tg_msg'] = (tg.send_video(st['tg_chat'], out, f"🦉 {ep['title']} ({int(ep['seconds'])}s)", [[('🚀 Post', f'post:{iid}'), ('🗑 Drop', f'drop:{iid}')]]) or {}).get('message_id')
        except Exception as e: log('preview send failed:', str(e)[:200])

def make_video(st, iid):
    if st['items'][iid].get('iq'): return make_iq(st, iid)
    it = st['items'][iid]; sc = it['script']; fmt = it['fmt']
    d = os.path.join(WORK, iid); os.makedirs(d, exist_ok=True)
    ep = os.path.join(d, 'ep.json'); json.dump(sc, open(ep, 'w'), indent=1, ensure_ascii=False)
    vo, img, out = os.path.join(d, 'vo'), os.path.join(d, 'img'), os.path.join(d, 'video.mp4')
    if not (os.path.isdir(vo) and len(os.listdir(vo)) == len(sc['lines'])):
        log('voice', it.get('voice')); voice.synth(sc['lines'], vo, it.get('voice'))
    if not images.enabled(): log('no Cloudflare token yet'); return
    try:
        log('pictures'); images.make_all(sc['image_prompts'], img, fmt, seed_base=abs(hash(iid)) % 10000)
    except images.QuotaExhausted:
        log('cloudflare quota: pictures continue next run'); return
    log('render'); total = compose.render(ep, vo, img, out, fmt)
    it.update(stage='preview', video=out, duration=round(total, 1))
    try: it['video_url'] = upload.public_url(out, f'bl_{iid}.mp4')  # runs don't share disks: keep the file on the release
    except Exception as e: log('could not store video:', str(e)[:200])
    who = '👨 male voice' if str(it.get('voice', '')).startswith(('am_', 'bm_')) else '👩 female voice'
    cap = f"🎬 {sc['title']}  ({int(total)}s, {who})\nPost it? It goes out at the next free slot." + (f"\n{it['video_url']}" if it.get('video_url') else '')
    if DRAFT: it['stage'] = 'approved'; return
    say(st, '📝 Script (check the facts):\n\n' + script.as_text(sc))
    try:
        it['tg_msg'] = (tg.send_video(st['tg_chat'], out, cap, [[('🚀 Post', f'post:{iid}'), ('✏️ Change', f'fix:{iid}')], [('🗑 Drop', f'drop:{iid}')]]) or {}).get('message_id')
    except Exception as e:
        log('preview send failed:', str(e)[:200]); say(st, cap + '\n(video too big for Telegram; it is ready)', [[('🚀 Post', f'post:{iid}'), ('🗑 Drop', f'drop:{iid}')]])


def publish(st, iid):
    it = st['items'][iid]; sc = it['script']; path = it['video']; res = it.setdefault('posted', {})
    if not os.path.exists(path) and it.get('video_url'):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        r = upload.requests.get(it['video_url'], timeout=(30, 600))
        if r.status_code == 200: open(path, 'wb').write(r.content)
    if not os.path.exists(path): log('video file missing, re-render'); it['stage'] = 'make'; return
    url = it.get('video_url')
    title = sc['title'] if it['fmt'] == 'long' or '#shorts' in sc['title'].lower() else (sc['title'][:88] + ' #shorts')
    desc = sc['description'] + ('\n\nSources:\n' + '\n'.join(sc['sources'][:5]) if sc.get('sources') else '')
    if upload.yt_enabled() and 'youtube' not in res:
        try: res['youtube'] = upload.yt_upload(path, title, desc, sc['tags'], privacy='private' if DRAFT else 'public'); log('youtube', res['youtube']); queue_thumb(st, iid, res['youtube'], it.get('thumb'), sc['title'])
        except Exception as e: log('youtube failed:', str(e)[:300])
    if not url:
        try: url = upload.public_url(path, f'bl_{iid}.mp4')
        except Exception as e: log('public url failed:', str(e)[:200])
    if upload.fb_enabled() and 'facebook' not in res:
        try:
            res['facebook'] = upload.fb_reel(path, sc['title'] + '\n\n' + desc, draft=DRAFT) if it['fmt'] == 'short' else upload.fb_video(path, sc['title'], desc, url, draft=DRAFT)
            log('facebook', res['facebook'])
        except Exception as e: log('facebook failed:', str(e)[:300])
    if not DRAFT and upload.ig_enabled() and it['fmt'] == 'short' and 'instagram' not in res and url:
        try: res['instagram'] = upload.ig_reel(path, sc['title'] + '\n\n' + sc['description'], url); log('instagram', res['instagram'])
        except Exception as e: log('instagram failed:', str(e)[:300])
    wanted = [k for k, ok in (('youtube', upload.yt_enabled()), ('facebook', upload.fb_enabled()), ('instagram', not DRAFT and upload.ig_enabled() and it['fmt'] == 'short')) if ok]
    if all(k in res for k in wanted) or it.get('post_tries', 0) >= 2:
        it['stage'] = 'done'; st['last_post_at'] = now().isoformat()
        if it.get('tg_msg'): tg.mark(st['tg_chat'], it.get('tg_msg'), '📥 In drafts' if DRAFT else '✅ Posted')
        if it['fmt'] == 'long': st['last_long_at'] = now().isoformat()
        st['posted'].append({'id': iid, 'topic': it['topic'], 'kind': it.get('kind', 'place'), 'title': sc['title'], 'at': now().isoformat(), **res})
        links = []
        if 'youtube' in res: links.append(f"YouTube (private): https://studio.youtube.com/video/{res['youtube']}/edit" if DRAFT else f"YouTube: https://youtu.be/{res['youtube']}")
        if 'facebook' in res: links.append('Facebook: scheduled ' + (dt.datetime.utcnow() + dt.timedelta(days=publish_hold_days())).strftime('%d %b') + ' (app: Content → Reels → Scheduled → Publish now)' if DRAFT else 'Facebook ✅')
        if 'instagram' in res: links.append('Instagram ✅')
        miss = [k for k in wanted if k not in res]
        say(st, (f"📥 Draft ready ({it['fmt']}): {sc['title']}\n" if DRAFT else f"✅ Posted: {sc['title']}\n") + '\n'.join(links) + (f"\n⚠️ Not posted on: {', '.join(miss)}" if miss else ''))
        shutil.rmtree(os.path.join(WORK, iid), ignore_errors=True)
    else:
        it['post_tries'] = it.get('post_tries', 0) + 1

# ------------------------------------------------------------------ Telegram events
HELP = ("Commands:\n/status - what is in the queue\n/next - make a new video now\n/topic <idea> - make a video about your own idea\n"
        "/postnow - post the next approved video right now\n/pause, /resume\nTo change a video: press ✏️ Change under it, then write what to change.")

def handle(st, ev):
    if st.get('tg_chat') is None:
        if ev['kind'] == 'text' and ev['text'].strip().startswith('/start'):
            st['tg_chat'] = ev['chat']; save(st)
            say(st, "👋 Professor Owl bot connected.\n" + HELP)
        return
    if ev['chat'] != st['tg_chat']: return
    if ev['kind'] == 'button':
        try: tg.answer(ev['cb'])   # fails if the tap is older than a few minutes; the tap still counts
        except Exception as e: log('answer failed (old tap, fine):', str(e)[:120])
        parts = ev['data'].split(':'); act, iid = parts[0], parts[1] if len(parts) > 1 else None
        it = st['items'].get(iid)
        if not it or it['stage'] in ('done', 'dropped'): return
        if act == 'post' and it['stage'] in ('approved', 'publish'):
            tg.mark(st['tg_chat'], ev.get('msg'), '✅ Approved'); return
        if act == 'post' and it['stage'] == 'preview':
            it['stage'] = 'approved'; it['approved_at'] = now().isoformat()
            it['tg_msg'] = ev.get('msg') or it.get('tg_msg'); tg.mark(st['tg_chat'], ev.get('msg'), '✅ Approved')
            ahead = len(open_items(st, ('approved', 'publish'))) - 1
            say(st, f"👍 Approved: {it['script']['title']}\n⏰ Goes out at {next_slot_text()}" + (f" (after {ahead} other video{'s' if ahead > 1 else ''})" if ahead > 0 else '') + '.')
        elif act == 'fix':
            for v in st['items'].values(): v.pop('await_notes', None)
            tg.mark(st['tg_chat'], ev.get('msg'), '✏️ Waiting for your changes…')
            it['await_notes'] = True; say(st, f"✏️ What should change in \"{it.get('topic')}\"? Reply with a message.")
        elif act == 'drop':
            tg.mark(st['tg_chat'], ev.get('msg'), '🗑 Dropped')
            it['stage'] = 'dropped'; say(st, '🗑 Dropped. I will make another one.')
        elif act in ('pick', 'more', 'ok', 'redo'):   # buttons from the old flow
            it['stage'] = 'dropped'
    else:
        txt = ev['text'].strip()
        if txt.startswith('/status'):
            rows = [f"• {v.get('topic', '?')[:60]} - {v['stage']}" for k, v in sorted(st['items'].items()) if v['stage'] in OPEN]
            say(st, f"Paused: {st['paused']}\nPosted so far: {len(st['posted'])}\nNext slot: {next_slot_text()}\nQueue:\n" + ('\n'.join(rows) or '(empty)'))
        elif txt.startswith('/postnow'): st['post_now'] = True; say(st, '🚀 Posting the next approved video now…')
        elif txt.startswith('/pause'): st['paused'] = True; say(st, '⏸ Paused. Nothing new will be made or posted.')
        elif txt.startswith('/resume'): st['paused'] = False; say(st, '▶️ Resumed.')
        elif txt.startswith('/next'):
            iid = pick_topic(st)
            if iid: say(st, f"✍️ Making a new video: {st['items'][iid]['topic']}")
        elif txt.startswith('/topic'):
            t = txt[len('/topic'):].strip()
            if t: pick_topic(st, t); say(st, f"✍️ Making your topic: {t}")
            else: say(st, 'Write it like: /topic The secret tunnels under Las Vegas')
        elif txt.startswith('/help') or txt.startswith('/start'): say(st, HELP)
        else:
            tgt = [k for k, v in st['items'].items() if v.get('await_notes') and v['stage'] in OPEN]
            if not tgt: tgt = open_items(st, ('preview',))[-1:]
            if tgt:
                it = st['items'][tgt[0]]
                it.update(stage='need_script', notes=txt); it.pop('await_notes', None)
                say(st, f"✍️ Remaking \"{it.get('topic')}\" with your notes …")
            else: say(st, HELP)

# ------------------------------------------------------------------ main
def main():
    st = load()
    if tg.enabled():
        try:
            evs, st['tg_offset'] = tg.updates(st.get('tg_offset', 0))
            for ev in evs:
                try: handle(st, ev)
                except Exception as e: log('could not handle', ev.get('kind'), str(e)[:200])
            save(st)
        except Exception as e: log('telegram read failed:', str(e)[:200])
    if not st.get('tg_chat'):
        log('waiting for the owner to send /start to the Telegram bot'); save(st); return
    try:
        for k, v in st['items'].items():          # the channel is Professor Owl now: unfinished old Backlore stories are dropped
            if not v.get('iq') and v['stage'] in OPEN: v['stage'] = 'dropped'
        for k, v in st['items'].items():          # items from the old one-at-a-time flow
            if v['stage'] == 'publish': v['stage'] = 'approved'
            if v['stage'] in ('choose', 'script'): v['stage'] = 'dropped' if v['stage'] == 'choose' else 'make'
        st.pop('current', None)
        if not st['paused']: do_thumbs(st); save(st)
        if not st['paused'] and DRAFT:
            fb_resched_drafts(st); save(st)
            for iid in open_items(st, ('preview', 'approved'))[:1]: publish(st, iid); save(st)
        if not st['paused']:
            # 1) post: one approved video per slot
            slot = current_slot(); ready = open_items(st, ('approved',))
            if not DRAFT and slot and ready and slot not in st.setdefault('slots_done', []):
                iid = ready[0]; publish(st, iid)
                if st['items'][iid]['stage'] == 'done':
                    st['slots_done'] = (st['slots_done'] + [slot])[-20:]
                save(st)
            # 2) produce: finish the video in progress, or start a new one if the queue is short
            if st.pop('post_now', False):
                ready = open_items(st, ('approved',))
                if ready: publish(st, ready[0]); save(st)
                else: say(st, 'Nothing approved yet. Press 🚀 Post under a video first.')
            if due_new_item(st): pick_topic(st); save(st)
            if want_long_iq(st): pick_long(st); save(st)
            act = open_items(st, ACTIVE)
            for iid in [k for k in act if not is_long(st, k)][:1] + [k for k in act if is_long(st, k)][:1]:   # Shorts first, they share the picture quota
                it = st['items'][iid]
                if it['stage'] == 'need_script': make_script(st, iid, it.pop('notes', None)); save(st)
                if it['stage'] == 'make': make_video(st, iid); save(st)
    except Exception:
        log('error:\n' + traceback.format_exc()[-1500:])
        say(st, '⚠️ Bot error, will retry next run:\n' + traceback.format_exc()[-600:])
    save(st)

if __name__ == '__main__':
    main()
