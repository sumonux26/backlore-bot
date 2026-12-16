"""Read-only check of the connected accounts (no uploads, no posts)."""
import os, sys, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import upload
if upload.yt_enabled():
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
