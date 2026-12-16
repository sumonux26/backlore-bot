"""Read-only check of the connected accounts (no uploads, no posts)."""
import os, sys, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import upload
if upload.yt_enabled():
    for k in ('YT_CLIENT_ID', 'YT_CLIENT_SECRET', 'YT_REFRESH_TOKEN'):  # shape only, never the value
        v = os.environ.get(k, ''); print(k, 'length', len(v), '| spaces/newlines around:', v != v.strip(),
                                        '| looks like client id:' if k == 'YT_CLIENT_ID' else '', v.strip().endswith('.apps.googleusercontent.com') if k == 'YT_CLIENT_ID' else '',
                                        '| starts GOCSPX:' if k == 'YT_CLIENT_SECRET' else '', v.strip().startswith('GOCSPX-') if k == 'YT_CLIENT_SECRET' else '',
                                        '| starts 1//:' if k == 'YT_REFRESH_TOKEN' else '', v.strip().startswith('1//') if k == 'YT_REFRESH_TOKEN' else '')
    try:
        tok = upload.yt_token()
        js = requests.get('https://www.googleapis.com/youtube/v3/channels', params={'part': 'snippet', 'mine': 'true'},
                          headers={'Authorization': f'Bearer {tok}'}, timeout=30).json()
        for c in js.get('items', []): print('YouTube channel:', c['snippet']['title'], c['snippet'].get('customUrl', ''), c['id'])
        if not js.get('items'): print('YouTube: no channel', str(js)[:200])
    except Exception as e: print('YouTube check failed:', str(e)[:200])
else: print('YouTube: not set')
if upload.fb_enabled():
    r = requests.get(f"{upload.GRAPH}/{os.environ['FB_PAGE_ID']}", params={'fields': 'name,username', 'access_token': os.environ['FB_PAGE_TOKEN']}, timeout=30).json()
    print('Facebook page:', r.get('name'), r.get('username'), r.get('error', {}).get('message', ''))
else: print('Facebook: not set')
