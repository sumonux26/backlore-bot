"""Backlore bot: topic -> (Telegram approve) -> script -> (approve) -> voice + pictures + video -> (approve) -> YouTube/Facebook/Instagram.
Runs on GitHub Actions; every run reads new Telegram messages/buttons, moves the current video one or more steps forward,
saves progress in state/ and exits. Quotas running out (Gemini, Cloudflare) just pause the work until a later run."""
import datetime as dt, json, os, random, re, shutil, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gemini, script, voice, images, compose, telegram as tg, upload

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
STATE = os.path.join(ROOT, 'state', 'state.json')
WORK = os.path.join(ROOT, 'work')
CFG = json.load(open(os.path.join(ROOT, 'config.json')))
TOPICS = json.load(open(os.path.join(ROOT, 'topics.json')))

def now(): return dt.datetime.now(dt.timezone.utc)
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

# ------------------------------------------------------------------ choosing what to make next
def want_long(st):
    return CFG.get('long_every_days') and hours_since(st.get('last_long_at')) > CFG['long_every_days'] * 24 and len(st['posted']) >= CFG.get('long_after_shorts', 4)

def due_new_item(st):
    if st['paused'] or st.get('current'): return False
    return hours_since(st.get('last_post_at')) >= CFG.get('min_hours_between_posts', 30) - CFG.get('prepare_ahead_hours', 10)

def offer_topics(st, fresh=False):
    used = set(st['used_topics'])
    n_tech = sum(1 for p in st['posted'] if p.get('kind') == 'tech')
    want_tech = len(st['posted']) and n_tech / max(1, len(st['posted'])) < CFG.get('tech_share', 0.22)
    pool = [t for t in TOPICS if t['id'] not in used]
    ideas = []
    if not fresh and pool:
        tech = [t for t in pool if t['kind'] == 'tech']; place = [t for t in pool if t['kind'] != 'tech']
        random.shuffle(tech); random.shuffle(place)
        ideas = (tech[:1] + place[:2]) if want_tech and tech else (place[:2] + tech[:1])
        ideas = [{'topic': t['topic'], 'kind': t['kind'], 'id': t['id']} for t in ideas[:3]]
    if len(ideas) < 3:
        recent = [p['topic'] for p in st['posted']] + [t['topic'] for t in TOPICS]
        try: ideas += [dict(i, id='g' + re.sub(r'\W+', '-', i['topic'].lower())[:40]) for i in script.topic_ideas(recent)]
        except gemini.QuotaExhausted: log('gemini quota: topic ideas later')
    if not ideas: return
    fmt = 'long' if want_long(st) else 'short'
    iid = now().strftime('%Y%m%d%H%M')
    # voices take turns: one video female, the next male, and so on
    voices = CFG.get('voices', ['af_heart', 'am_michael'])
    st['voice_turn'] = st.get('voice_turn', -1) + 1
    st['items'][iid] = {'stage': 'choose', 'ideas': ideas[:3], 'fmt': fmt, 'created': now().isoformat(),
                        'voice': voices[st['voice_turn'] % len(voices)]}
    st['current'] = iid
    rows = [[(f"{k + 1}. {i['topic'][:60]}", f'pick:{iid}:{k}')] for k, i in enumerate(ideas[:3])]
    rows.append([('🔄 New ideas', f'more:{iid}')])
    kind = 'long video (8-10 min)' if fmt == 'long' else 'Short'
    say(st, f"Next {kind}: pick a topic 👇\n\n" + '\n'.join(f"{k + 1}. {i['topic']}" + (' 🤖' if i.get('kind') == 'tech' else '') for k, i in enumerate(ideas[:3])), rows)

# ------------------------------------------------------------------ steps
def make_script(st, iid, notes=None):
    it = st['items'][iid]
    try:
        sc, model = script.write(it['topic'], it['fmt'], notes=notes, previous=it.get('script'))
    except gemini.QuotaExhausted:
        log('gemini quota: script later'); it['stage'] = 'need_script'; return
    except Exception as e:
        log('script failed:', str(e)[:300]); it['stage'] = 'need_script'; it['script_fail'] = it.get('script_fail', 0) + 1
        if it['script_fail'] >= 3: say(st, f"⚠️ Couldn't write a good script for \"{it['topic']}\". Pick another topic?", [[('🔄 Other topics', f'more:{iid}')]])
        return
    it.update(script=sc, stage='script', script_model=model)
    for d in ('vo', 'img'):  # a new script means new voice and pictures
        shutil.rmtree(os.path.join(WORK, iid, d), ignore_errors=True)
    say(st, script.as_text(sc) + "\n\n✅ approve, or reply with changes (e.g. \"make the hook funnier\").",
        [[('✅ Approve script', f'ok:{iid}'), ('🔄 Rewrite', f'redo:{iid}')], [('↩️ Other topic', f'more:{iid}')]])

def make_video(st, iid):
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
    cap = f"🎬 {sc['title']}  ({int(total)}s, {who})\nPost it?" + (f"\n{it['video_url']}" if it.get('video_url') else '')
    try:
        tg.send_video(st['tg_chat'], out, cap, [[('🚀 Post', f'post:{iid}'), ('✏️ Change', f'fix:{iid}')], [('🗑 Drop', f'drop:{iid}')]])
    except Exception as e:
        log('preview send failed:', str(e)[:200]); say(st, cap + '\n(video too big for Telegram; it is ready)', [[('🚀 Post', f'post:{iid}'), ('🗑 Drop', f'drop:{iid}')]])

def in_post_window():
    h = now().hour; a, b = CFG.get('post_hours_utc', [13, 21])
    return a <= h < b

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
        try: res['youtube'] = upload.yt_upload(path, title, desc, sc['tags']); log('youtube', res['youtube'])
        except Exception as e: log('youtube failed:', str(e)[:300])
    if not url:
        try: url = upload.public_url(path, f'bl_{iid}.mp4')
        except Exception as e: log('public url failed:', str(e)[:200])
    if upload.fb_enabled() and 'facebook' not in res:
        try:
            res['facebook'] = upload.fb_reel(path, sc['title'] + '\n\n' + desc) if it['fmt'] == 'short' else upload.fb_video(path, sc['title'], desc, url)
            log('facebook', res['facebook'])
        except Exception as e: log('facebook failed:', str(e)[:300])
    if upload.ig_enabled() and it['fmt'] == 'short' and 'instagram' not in res and url:
        try: res['instagram'] = upload.ig_reel(path, sc['title'] + '\n\n' + sc['description'], url); log('instagram', res['instagram'])
        except Exception as e: log('instagram failed:', str(e)[:300])
    wanted = [k for k, ok in (('youtube', upload.yt_enabled()), ('facebook', upload.fb_enabled()), ('instagram', upload.ig_enabled() and it['fmt'] == 'short')) if ok]
    if all(k in res for k in wanted) or it.get('post_tries', 0) >= 2:
        it['stage'] = 'done'; st['current'] = None; st['last_post_at'] = now().isoformat()
        if it['fmt'] == 'long': st['last_long_at'] = now().isoformat()
        st['posted'].append({'id': iid, 'topic': it['topic'], 'kind': it.get('kind', 'place'), 'title': sc['title'], 'at': now().isoformat(), **res})
        links = []
        if 'youtube' in res: links.append(f"YouTube: https://youtu.be/{res['youtube']}")
        if 'facebook' in res: links.append('Facebook ✅')
        if 'instagram' in res: links.append('Instagram ✅')
        miss = [k for k in wanted if k not in res]
        say(st, f"✅ Posted: {sc['title']}\n" + '\n'.join(links) + (f"\n⚠️ Not posted on: {', '.join(miss)}" if miss else ''))
        shutil.rmtree(os.path.join(WORK, iid), ignore_errors=True)
    else:
        it['post_tries'] = it.get('post_tries', 0) + 1

# ------------------------------------------------------------------ Telegram events
def handle(st, ev):
    if st.get('tg_chat') is None:
        if ev['kind'] == 'text' and ev['text'].strip().startswith('/start'):
            st['tg_chat'] = ev['chat']; save(st)
            say(st, "👋 Backlore bot connected. I'll send you topics, scripts and videos to approve here.\nCommands: /next /status /pause /resume")
        return
    if ev['chat'] != st['tg_chat']: return
    if ev['kind'] == 'button':
        tg.answer(ev['cb'])
        parts = ev['data'].split(':'); act, iid = parts[0], parts[1] if len(parts) > 1 else None
        it = st['items'].get(iid)
        if not it or it['stage'] in ('done', 'dropped'): return
        if act == 'pick':
            idea = it['ideas'][int(parts[2])]
            it.update(topic=idea['topic'], kind=idea.get('kind', 'place'), stage='need_script')
            st['used_topics'].append(idea.get('id', idea['topic']))
            say(st, f"✍️ Writing: {idea['topic']} …")
        elif act == 'more':
            it['stage'] = 'dropped'; st['current'] = None; offer_topics(st, fresh=True)
        elif act == 'ok' and it['stage'] == 'script':
            it['stage'] = 'make'; say(st, '🎨 Making the voice, pictures and video …')
        elif act == 'redo':
            it['stage'] = 'need_script'; it['notes'] = 'Write a fresh, better version.'
        elif act == 'post' and it['stage'] == 'preview':
            it['stage'] = 'publish'
            say(st, '🚀 Posting now …' if in_post_window() else f"⏰ Will post in the best time for US/UK viewers ({CFG.get('post_hours_utc', [13, 21])[0]}:00 UTC).")
        elif act == 'fix':
            it['await_notes'] = True; say(st, "✏️ Reply with what to change.")
        elif act == 'drop':
            it['stage'] = 'dropped'; st['current'] = None; say(st, '🗑 Dropped.')
    else:
        txt = ev['text'].strip(); cur = st['items'].get(st.get('current') or '')
        if txt.startswith('/status'):
            say(st, f"Paused: {st['paused']}\nCurrent: {(cur or {}).get('topic', '-')} ({(cur or {}).get('stage', '-')})\nPosted: {len(st['posted'])}")
        elif txt.startswith('/pause'): st['paused'] = True; say(st, '⏸ Paused.')
        elif txt.startswith('/resume'): st['paused'] = False; say(st, '▶️ Resumed.')
        elif txt.startswith('/next'):
            if cur and cur['stage'] not in ('done', 'dropped'): say(st, 'Still working on the current one. Drop it first if you want a new one.')
            else: st['current'] = None; offer_topics(st)
        elif cur and cur['stage'] in ('script', 'preview', 'make'):
            cur.update(stage='need_script', notes=txt, await_notes=False); say(st, '✍️ Rewriting with your notes …')
        elif cur and cur['stage'] == 'choose':
            cur.update(topic=txt, kind='place', stage='need_script'); say(st, f"✍️ Writing your topic: {txt} …")

# ------------------------------------------------------------------ main
def main():
    st = load()
    if tg.enabled():
        try:
            evs, st['tg_offset'] = tg.updates(st.get('tg_offset', 0))
            for ev in evs: handle(st, ev)
            save(st)
        except Exception as e: log('telegram read failed:', str(e)[:200])
    if not st.get('tg_chat'):
        log('waiting for the owner to send /start to the Telegram bot'); save(st); return
    try:
        if due_new_item(st): offer_topics(st)
        iid = st.get('current'); it = st['items'].get(iid or '')
        if it and it['stage'] == 'need_script':
            make_script(st, iid, it.pop('notes', None)); save(st)
        if it and it['stage'] == 'make':
            make_video(st, iid); save(st)
        if it and it['stage'] == 'publish' and in_post_window():
            publish(st, iid)
    except Exception:
        log('error:\n' + traceback.format_exc()[-1500:])
        say(st, '⚠️ Bot error, will retry next run:\n' + traceback.format_exc()[-600:])
    save(st)

if __name__ == '__main__':
    main()
