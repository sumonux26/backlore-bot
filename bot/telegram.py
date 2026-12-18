"""Telegram approvals. The bot talks only to its owner's chat (the first chat that sends /start, saved in state)."""
import json, os, time
import requests

def _api(method, **kw):
    tok = os.environ['TG_BOT_TOKEN']
    files = kw.pop('files', None)
    for attempt in range(3):
        try:
            r = requests.post(f'https://api.telegram.org/bot{tok}/{method}', data=kw if files else None,
                              json=None if files else kw, files=files, timeout=300 if files else 60)
            js = r.json()
            if js.get('ok'): return js['result']
            if r.status_code == 429: time.sleep(js.get('parameters', {}).get('retry_after', 5)); continue
            raise RuntimeError(f'telegram {method}: {r.text[:300]}')
        except requests.RequestException:
            time.sleep(5)
    raise RuntimeError(f'telegram {method}: failed')

def enabled():
    return bool(os.environ.get('TG_BOT_TOKEN'))

def buttons(rows):
    """rows: [[('label', 'data'), ...], ...]"""
    return json.dumps({'inline_keyboard': [[{'text': t, 'callback_data': d} for t, d in row] for row in rows]})

def send(chat, text, rows=None):
    kw = {'chat_id': chat, 'text': text[:4000], 'disable_web_page_preview': True}
    if rows: kw['reply_markup'] = buttons(rows)
    return _api('sendMessage', **kw)

def send_long(chat, text, rows=None):
    """split long text over several messages; buttons go on the last one"""
    parts, cur = [], ''
    for line in text.split('\n'):
        if len(cur) + len(line) > 3800: parts.append(cur); cur = ''
        cur += line + '\n'
    parts.append(cur)
    for i, p in enumerate(parts):
        m = send(chat, p, rows if i == len(parts) - 1 else None)
    return m

def send_video(chat, path, caption, rows=None):
    kw = {'chat_id': str(chat), 'caption': caption[:1000], 'supports_streaming': 'true'}
    if rows: kw['reply_markup'] = buttons(rows)
    with open(path, 'rb') as f:
        return _api('sendVideo', files={'video': f}, **kw)

def answer(callback_id, text=''):
    try: _api('answerCallbackQuery', callback_query_id=callback_id, text=text[:180])
    except Exception: pass

def mark(chat, msg, label):
    """swap a message's buttons for one status label, so the owner can see the tap was taken"""
    if not (chat and msg): return
    try: _api('editMessageReplyMarkup', chat_id=chat, message_id=msg, reply_markup=buttons([[(label[:60], 'noop')]]))
    except Exception: pass

def updates(offset):
    """new updates after `offset` -> (list of events, new offset). Events: {'chat', 'kind': 'button'|'text', 'data'|'text', 'cb'}"""
    res = _api('getUpdates', offset=offset, timeout=0, allowed_updates=['message', 'callback_query'])
    ev = []
    for u in res:
        offset = max(offset, u['update_id'] + 1)
        if 'callback_query' in u:
            q = u['callback_query']
            ev.append({'chat': q['message']['chat']['id'], 'kind': 'button', 'data': q.get('data', ''), 'cb': q['id'], 'msg': q['message'].get('message_id')})
        elif 'message' in u and u['message'].get('text'):
            m = u['message']
            ev.append({'chat': m['chat']['id'], 'kind': 'text', 'text': m['text']})
    return ev, offset
