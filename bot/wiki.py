"""Free fact source when Google Search grounding is not available: Wikipedia articles about the topic."""
import requests
API = 'https://en.wikipedia.org/w/api.php'
H = {'User-Agent': 'BackloreBot/1.0 (educational YouTube channel; github.com/sumonux26/backlore-bot)'}

def research(topic, n=2, chars=9000):
    """-> [(title, url, plain text)] for the best matching articles"""
    r = requests.get(API, params={'action': 'query', 'list': 'search', 'srsearch': topic, 'srlimit': n, 'format': 'json'}, headers=H, timeout=30).json()
    out = []
    for hit in r.get('query', {}).get('search', [])[:n]:
        t = hit['title']
        e = requests.get(API, params={'action': 'query', 'prop': 'extracts', 'explaintext': 1, 'exchars': chars, 'titles': t,
                                      'format': 'json', 'redirects': 1}, headers=H, timeout=30).json()
        for pg in e.get('query', {}).get('pages', {}).values():
            if pg.get('extract'):
                out.append((pg['title'], 'https://en.wikipedia.org/wiki/' + pg['title'].replace(' ', '_'), pg['extract']))
    return out
