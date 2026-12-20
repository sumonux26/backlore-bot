"""Upload to YouTube (Data API v3), a Facebook Page and Instagram (Graph API, Page token)."""
import os, json, time, socket, requests
import urllib3.util.connection as _uc
_uc.allowed_gai_family = lambda: socket.AF_INET  # force IPv4: big uploads to Facebook stall over the runner's IPv6 path

# ------------------------------------------------------------------ YouTube
FB_HOLD_DAYS = int(os.environ.get('FB_HOLD_DAYS', '10'))   # draft mode: Facebook posts are scheduled this many days ahead
def fb_hold_ts(): return int(time.time()) + FB_HOLD_DAYS * 86400

def yt_token():
    r = requests.post('https://oauth2.googleapis.com/token', data={
        'client_id': os.environ['YT_CLIENT_ID'].strip(), 'client_secret': os.environ['YT_CLIENT_SECRET'].strip(),
        'refresh_token': os.environ['YT_REFRESH_TOKEN'].strip(), 'grant_type': 'refresh_token'}, timeout=60)
    if r.status_code != 200:  # the error code (e.g. invalid_client / invalid_grant) never contains the secrets
        raise RuntimeError(f"YouTube token {r.status_code}: {r.json().get('error')} - {r.json().get('error_description', '')}")
    return r.json()['access_token']

def yt_enabled():
    return all(os.environ.get(k) for k in ('YT_CLIENT_ID', 'YT_CLIENT_SECRET', 'YT_REFRESH_TOKEN'))

def yt_upload(path, title, description, tags, thumb=None, privacy='public'):
    tok = yt_token()
    meta = {'snippet': {'title': title[:100], 'description': description[:4900], 'tags': tags[:20], 'categoryId': '27', 'defaultLanguage': 'en', 'defaultAudioLanguage': 'en'},
            'status': {'privacyStatus': privacy, 'selfDeclaredMadeForKids': False, 'embeddable': True}}
    size = os.path.getsize(path)
    r = requests.post('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status',
                      headers={'Authorization': f'Bearer {tok}', 'Content-Type': 'application/json; charset=UTF-8',
                               'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(size)},
                      data=json.dumps(meta), timeout=60)
    if r.status_code != 200: raise RuntimeError(f'YT init {r.status_code}: ' + r.text[:400])
    url = r.headers['Location']
    for attempt in range(5):
        with open(path, 'rb') as f:
            u = requests.put(url, data=f, headers={'Authorization': f'Bearer {tok}', 'Content-Type': 'video/mp4'}, timeout=3600)
        if u.status_code in (200, 201):
            vid = u.json()['id']; break
        if u.status_code == 403 and 'quota' in u.text.lower():
            raise RuntimeError('YouTube quota: ' + u.text[:300])
        time.sleep(20 * (attempt + 1))
    else:
        raise RuntimeError('YouTube upload failed: ' + u.text[:300])
    if thumb and os.path.exists(thumb):
        try:
            with open(thumb, 'rb') as f:
                requests.post(f'https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}',
                              headers={'Authorization': f'Bearer {tok}', 'Content-Type': 'image/jpeg'}, data=f, timeout=120)
        except Exception:
            pass  # custom thumbnails need a verified channel; not fatal
    return vid


GRAPH = 'https://graph.facebook.com/v21.0'
GRAPHV = 'https://graph-video.facebook.com/v21.0'

def fb_enabled():
    return all(os.environ.get(k) for k in ('FB_PAGE_ID', 'FB_PAGE_TOKEN'))


def _gh():
    tok, repo = os.environ.get('GH_TOKEN'), os.environ.get('GITHUB_REPOSITORY')
    if not (tok and repo): raise RuntimeError('GH_TOKEN/GITHUB_REPOSITORY missing')
    return repo, {'Authorization': f'Bearer {tok}', 'Accept': 'application/vnd.github+json'}

def public_url(path, name=None):
    """Put a (public anyway) video on the 'media' release of this public repo and return its URL.
    Facebook fetches from there (direct upload from the runner is far too slow); weekly compilations reuse episode files."""
    repo, h = _gh()
    r = requests.get(f'https://api.github.com/repos/{repo}/releases/tags/media', headers=h, timeout=30)
    if r.status_code == 404:
        r = requests.post(f'https://api.github.com/repos/{repo}/releases', headers=h, timeout=30,
                          json={'tag_name': 'media', 'name': 'media (video files)', 'body': 'auto'})
    r.raise_for_status(); rel = r.json()
    for a in rel.get('assets', []):  # keep the release small: temp files 3 days, episode files 30 days
        keep = 30 if a['name'].startswith('ep_') else 3
        if a['created_at'] < time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() - keep * 86400)):
            requests.delete(a['url'], headers=h, timeout=30)
        elif name and a['name'] == name:
            return a['browser_download_url']
    name = name or f"{int(time.time())}_{os.path.basename(path)}"
    with open(path, 'rb') as f:
        u = requests.post(rel['upload_url'].split('{')[0], params={'name': name}, data=f, timeout=(30, 900),
                          headers=dict(h, **{'Content-Type': 'video/mp4'}))
    if u.status_code not in (200, 201): raise RuntimeError(f'release upload {u.status_code}: ' + u.text[:200])
    return u.json()['browser_download_url']

def fb_video(path, title, description, url=None, draft=False):
    """Facebook fetches the file from our public GitHub release (direct upload from the runner is far too slow)"""
    pid, tok = os.environ['FB_PAGE_ID'], os.environ['FB_PAGE_TOKEN']
    meta = {'access_token': tok, 'title': title[:250], 'description': description[:5000], 'published': 'false' if draft else 'true', **({'scheduled_publish_time': fb_hold_ts()} if draft else {})}
    url = url or public_url(path); last = ''
    for k in range(3):
        for u_ in (url, requests.head(url, allow_redirects=False, timeout=30).headers.get('Location')):
            if not u_: continue
            r = requests.post(f'{GRAPHV}/{pid}/videos', data=dict(meta, file_url=u_), timeout=(30, 600))
            if r.status_code == 200 and r.json().get('id'): return r.json()['id']
            last = f'{r.status_code} {r.text[:300]}'; print('FB file_url failed:', last, flush=True)
        time.sleep(60)
    raise RuntimeError('FB video: ' + last)

def fb_link(message, link):
    """fallback when Facebook's video upload service refuses: a normal Page post with the YouTube link"""
    pid, tok = os.environ['FB_PAGE_ID'], os.environ['FB_PAGE_TOKEN']
    r = requests.post(f'{GRAPH}/{pid}/feed', data={'access_token': tok, 'message': message[:5000], 'link': link}, timeout=60)
    if r.status_code != 200: raise RuntimeError(f'FB link post {r.status_code}: ' + r.text[:300])
    return 'link:' + r.json().get('id', '')

def fb_reel(path, description, draft=False):
    pid, tok = os.environ['FB_PAGE_ID'], os.environ['FB_PAGE_TOKEN']
    r = requests.post(f'{GRAPH}/{pid}/video_reels', data={'upload_phase': 'start', 'access_token': tok}, timeout=60)
    if r.status_code != 200: raise RuntimeError(f'FB reel start {r.status_code}: ' + r.text[:400])
    vid = r.json()['video_id']
    u = None
    try:
        u = requests.post(f'https://rupload.facebook.com/video-upload/v21.0/{vid}',
                          headers={'Authorization': f'OAuth {tok}', 'file_url': public_url(path)}, timeout=(30, 600))
    except Exception as e:
        print('FB reel file_url failed:', str(e)[:200], flush=True)
    if u is None or u.status_code != 200:
        size = os.path.getsize(path)
        with open(path, 'rb') as f:
            u = requests.post(f'https://rupload.facebook.com/video-upload/v21.0/{vid}',
                              headers={'Authorization': f'OAuth {tok}', 'offset': '0', 'file_size': str(size)}, data=f, timeout=(30, 900))
    if u.status_code != 200: raise RuntimeError(f'FB reel upload {u.status_code}: ' + u.text[:400])
    fin = requests.post(f'{GRAPH}/{pid}/video_reels', data={'access_token': tok, 'video_id': vid, 'upload_phase': 'finish',
                                                         **({'video_state': 'SCHEDULED', 'scheduled_publish_time': fb_hold_ts()} if draft else {'video_state': 'PUBLISHED'}), 'description': description[:2000]}, timeout=120)
    if fin.status_code != 200: raise RuntimeError(f'FB reel finish {fin.status_code}: ' + fin.text[:400])
    return vid

def fb_schedule(vid, ts):
    """move an existing Facebook draft reel/video to 'scheduled' at unix time ts; returns '' on success, else the error"""
    pid, tok = os.environ['FB_PAGE_ID'], os.environ['FB_PAGE_TOKEN']; errs = []
    tries = ((f'{GRAPH}/{pid}/video_reels', {'upload_phase': 'finish', 'video_id': vid, 'video_state': 'SCHEDULED', 'scheduled_publish_time': ts}),
             (f'{GRAPH}/{vid}', {'published': 'false', 'scheduled_publish_time': ts}))
    for url, data in tries:
        try:
            r = requests.post(url, data={'access_token': tok, **data}, timeout=60)
            if r.status_code == 200 and 'error' not in r.text: return ''
            errs.append(f'{r.status_code} {r.text[:160]}')
        except Exception as e: errs.append(str(e)[:160])
    return ' | '.join(errs)

# ------------------------------------------------------------------ Instagram (Reels via the Page token; IG account must be a
# Professional account linked to the Facebook Page, token needs instagram_basic + instagram_content_publish)
def ig_enabled():
    return all(os.environ.get(k) for k in ('IG_USER_ID', 'FB_PAGE_TOKEN'))

def ig_reel(path, caption, url=None):
    uid, tok = os.environ['IG_USER_ID'], os.environ['FB_PAGE_TOKEN']
    url = url or public_url(path)
    r = requests.post(f'{GRAPH}/{uid}/media', data={'access_token': tok, 'media_type': 'REELS', 'video_url': url,
                                                    'caption': caption[:2200], 'share_to_feed': 'true'}, timeout=120)
    if r.status_code != 200: raise RuntimeError(f'IG container {r.status_code}: ' + r.text[:300])
    cid = r.json()['id']
    for _ in range(60):  # Instagram downloads and processes the video first
        s = requests.get(f'{GRAPH}/{cid}', params={'fields': 'status_code,status', 'access_token': tok}, timeout=60).json()
        if s.get('status_code') == 'FINISHED': break
        if s.get('status_code') in ('ERROR', 'EXPIRED'): raise RuntimeError('IG processing: ' + json.dumps(s)[:300])
        time.sleep(10)
    p = requests.post(f'{GRAPH}/{uid}/media_publish', data={'access_token': tok, 'creation_id': cid}, timeout=120)
    if p.status_code != 200: raise RuntimeError(f'IG publish {p.status_code}: ' + p.text[:300])
    return p.json()['id']

def yt_set_thumb(video_id, path):
    """'' when YouTube took the picture, else the reason (a channel needs a verified phone number for custom thumbnails)"""
    tok = yt_token()
    with open(path, 'rb') as f:
        r = requests.post(f'https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}',
                          headers={'Authorization': f'Bearer {tok}', 'Content-Type': 'image/jpeg'}, data=f, timeout=120)
    return '' if r.status_code == 200 else f'{r.status_code}: ' + r.text[:300]
