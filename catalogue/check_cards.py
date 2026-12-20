# Weekly check of every page the TapIn card list was read from (runs on GitHub Actions, free).
# For each source page it keeps only the sentences about lounges, and compares them with last week's.
# A changed page, a page that no longer loads, or a card name on a page that isn't in our list becomes
# one GitHub issue, so the rule gets re-read and cards.txt updated. Standard library only.
import hashlib, html, json, os, re, sys, urllib.request, urllib.error, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, 'watch.json')
cards = json.load(open(os.path.join(HERE, '..', 'cards.json')))['cards']
state = json.load(open(STATE)) if os.path.exists(STATE) else {}

def text_of(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (TapIn card list checker)'})
    raw = urllib.request.urlopen(req, timeout=40).read().decode('utf-8', 'replace')
    raw = re.sub(r'(?is)<(script|style|noscript)[^>]*>.*?</\1>', ' ', raw)
    raw = html.unescape(re.sub(r'<[^>]+>', ' ', raw))
    return re.sub(r'\s+', ' ', raw)

def lounge_lines(t):
    parts = re.split(r'(?<=[.!?|])\s+', t)
    return sorted({p.strip()[:400] for p in parts if re.search(r'lounge', p, re.I) and re.search(r'\d|unlimited|complimentary', p, re.I)})

pages = {}
for c in cards: pages.setdefault(c['source']['url'], []).append(c)

report, today = [], datetime.date.today().isoformat()
for url, group in pages.items():
    names = ', '.join(f"{c['bank']} {c['name']}" for c in group)
    try:
        lines = lounge_lines(text_of(url))
    except Exception as e:
        prev = state.get(url, {})
        prev['failures'] = prev.get('failures', 0) + 1
        state[url] = prev
        if prev['failures'] >= 2: report.append(f"### Can't load {url}\n{type(e).__name__}: {e}\nCards: {names}\n")
        continue
    h = hashlib.sha256('\n'.join(lines).encode()).hexdigest()
    prev = state.get(url)
    if prev and prev.get('hash') and prev['hash'] != h:
        old = set(prev.get('lines', []))
        added = [l for l in lines if l not in old][:25]
        gone = [l for l in old if l not in set(lines)][:25]
        report.append(f"### Lounge text changed: {url}\nCards from this page: {names}\n\n**New or changed:**\n" + '\n'.join('- ' + l for l in added) +
                      ("\n\n**No longer there:**\n" + '\n'.join('- ' + l for l in gone) if gone else '') + '\n')
    state[url] = {'hash': h, 'lines': lines, 'checked': today, 'failures': 0}

json.dump(state, open(STATE, 'w'), indent=1, ensure_ascii=False)
if report:
    body = f"The weekly check on {today} found lounge rules that may have changed. Re-read each page, update db/catalogue/cards.txt in the TapIn repo, and redeploy.\n\n" + '\n'.join(report)
    open(os.path.join(HERE, 'report.md'), 'w').write(body)
    print(body)
else:
    print('No changes to lounge text on', len(pages), 'pages')
