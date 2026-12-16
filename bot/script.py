"""Topic ideas and scripts for Backlore (English, UK/USA/Europe backstories + some AI/tech history).
Facts are researched with Google Search grounding; every script carries its sources."""
import json, re
import gemini, wiki

STYLE = ("cinematic painted illustration, rich warm documentary style, detailed digital painting, "
         "dramatic light, no text, no letters, no logos, no watermark")

SHAPE = """
SHAPE OF EVERY VIDEO (follow exactly):
1. HOOK (line 1): the very first words must already be the shock. Most viewers decide in 1-2 seconds.
   One punchy sentence of max 10 words stating the most surprising concrete fact (a number, a place, a strange claim),
   optionally followed by a 2-4 word twist. Max 14 words in total. NO setup, NO "This is...", "Did you know",
   "Imagine", "Meet", "Have you ever". Examples:
   "London Bridge is sitting in the middle of the Arizona desert."
   "Six million skeletons are stacked under the streets of Paris. On purpose."
2. BRIDGE (line 2): a short question that sends us back in time, max 7 words. Example: "So, how did it get here?"
   Mark it with "rewind": {"from": 2026, "to": <the year the story starts>, "place": "<one or two words, e.g. LONDON>"}.
3. STORY: tell what happened in time order, one clear idea per line, plain spoken English, short sentences,
   a little drama and wonder, no jargon. Give exact years, numbers and names where they matter.
4. PAYOFF: end on a satisfying final fact that closes the loop with the hook.
5. Last line: "Follow for more strange stories behind famous places." (or "...behind famous inventions." for tech topics)
"""

RULES = """
RULES:
- Only facts you verified with Google Search. No invented quotes, numbers or dates. If sources disagree, say "about" or pick the safer claim.
- No politics, no religion debates, no gore. Real people may be named, but image prompts never show a real person's face:
  show them from behind, as a silhouette, or show their hands/objects instead.
- Labels: give a short on-screen label (a year, place, or number like "$2,460,000" / "10,276 blocks") on 3–5 important lines.
- "img": an English image prompt for that line (what we SEE, one scene, vertical-friendly composition with the subject in the
  centre). Reuse the previous image by writing "same" when the line continues the same scene (the bridge line always uses "same").
- hook_banner: 3–6 words in capitals that say the shocking fact of the hook (readable with the sound off), e.g. "LONDON BRIDGE IS IN ARIZONA?!".
- title: YouTube title, max 70 characters, curiosity + clarity, no clickbait lies. Add #shorts only for shorts.
"""

SCHEMA = """
Answer with ONLY this JSON (no markdown):
{"title": "...", "hook_banner": "...", "description": "2-3 sentences + 3 hashtags", "tags": ["...", "..."],
 "lines": [{"t": "spoken line", "img": "image prompt or same", "label": "optional", "rewind": {"from": 2026, "to": 1831, "place": "LONDON"}}],
 "sources": ["https://...", "https://..."]}
"""

LENGTH = {'short': "LENGTH: 8 to 11 lines, about 105-130 words in total (40-50 seconds). Every line must earn its place: cut background, keep the surprises.",
          'long': "LENGTH: 70 to 95 lines, about 1300-1500 words (8-10 minutes). Use chapters of 8-12 lines, each starting with a mini-hook."}

def write(topic, fmt='short', notes=None, previous=None):
    prompt = (f"You write scripts for 'Backlore', a YouTube channel about the strange backstories of famous places and inventions "
              f"in the UK, USA and Europe. Audience: curious English speakers in the US and UK.\nTOPIC: {topic}\n"
              + SHAPE + RULES + LENGTH[fmt] + SCHEMA)
    if previous and notes:
        prompt += f"\nHere is the previous draft:\n{json.dumps(previous, ensure_ascii=False)}\nRewrite it following these notes from the producer: {notes}\n"
    try:
        txt, model = gemini.generate(prompt, search=True, temperature=0.8)
    except gemini.QuotaExhausted:
        # no Google Search quota: write from Wikipedia articles instead, and cite them
        refs = wiki.research(topic)
        if not refs: raise
        ref_txt = '\n\n'.join(f"SOURCE {i + 1}: {t} ({u})\n{x}" for i, (t, u, x) in enumerate(refs))
        prompt2 = prompt.replace('Only facts you verified with Google Search.', 'Only facts stated in the SOURCES below.')
        prompt2 += f"\nSOURCES (use only these facts; put their URLs in \"sources\"):\n{ref_txt}\n"
        txt, model = gemini.generate(prompt2, json_out=True, temperature=0.8)
        model += ' +wikipedia'
    sc = gemini.parse_json(txt)
    return validate(sc, fmt), model

def validate(sc, fmt):
    lines = [l for l in sc.get('lines', []) if str(l.get('t', '')).strip()]
    if len(lines) < (8 if fmt == 'short' else 40): raise ValueError(f'script too short: {len(lines)} lines')
    # image ids: "same" continues the previous picture
    imgs, prompts = [], {}
    for i, l in enumerate(lines):
        p = str(l.get('img', 'same')).strip()
        if i == 0 or (p.lower() != 'same' and p):
            key = f's{len(prompts) + 1}'; prompts[key] = (p if p.lower() != 'same' else sc.get('title', '')) + ', ' + STYLE
        imgs.append(key)
    out = []
    for i, (l, key) in enumerate(zip(lines, imgs)):
        d = {'t': re.sub(r'\s+', ' ', str(l['t'])).strip(), 'img': key}
        if l.get('label'): d['label'] = str(l['label'])[:28]
        if i == 1:
            rw = l.get('rewind') or {}
            try: d['rewind'] = {'from': int(rw.get('from', 2026)), 'to': int(rw['to']), 'place': str(rw.get('place', ''))[:14]}
            except Exception: pass
        out.append(d)
    if len(out) > 1: out[0]['gap'] = 0.08
    banner = str(sc.get('hook_banner', '')).upper()[:34]
    title = str(sc.get('title', ''))[:95]
    return {'title': title, 'hook_banner': banner, 'description': str(sc.get('description', '')),
            'tags': [str(t) for t in sc.get('tags', [])][:15], 'lines': out, 'image_prompts': prompts,
            'sources': [str(s) for s in sc.get('sources', [])][:8], 'fmt': fmt}

def topic_ideas(recent, kind_mix=True, n=3):
    """3 fresh topic ideas (Google-grounded) that are not in `recent`"""
    prompt = (f"Suggest {n} topics for 'Backlore', a channel about surprising, true backstories of famous places in the UK, USA and Europe"
              + (" (one of them may instead be a surprising story from the history of computers or AI)" if kind_mix else "")
              + ". Each must have a clear twist that can be told in 60 seconds, be family-friendly and non-political, and be verifiable."
              f"\nDo NOT repeat these: {', '.join(recent[-40:]) or 'none'}\n"
              'Answer with ONLY JSON: [{"topic": "one line", "kind": "place" or "tech", "region": "UK/USA/Europe", "why": "the twist in 12 words"}]')
    try: txt, _ = gemini.generate(prompt, search=True, temperature=1.0)
    except gemini.QuotaExhausted: txt, _ = gemini.generate(prompt, json_out=True, temperature=1.0)
    ideas = gemini.parse_json(txt)
    return [i for i in ideas if isinstance(i, dict) and i.get('topic')][:n]

def as_text(sc):
    """readable script for Telegram"""
    rows = [f"🎬 {sc['title']}", f"🟨 {sc['hook_banner']}", '']
    for i, l in enumerate(sc['lines'], 1):
        extra = f"  [{l['label']}]" if l.get('label') else ''
        if l.get('rewind'): extra += f"  ⏪ {l['rewind']['from']}→{l['rewind']['to']}"
        rows.append(f"{i}. {l['t']}{extra}")
    if sc.get('sources'): rows += ['', 'Sources:'] + [f"• {s}" for s in sc['sources'][:5]]
    return '\n'.join(rows)
