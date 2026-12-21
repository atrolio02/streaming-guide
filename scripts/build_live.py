"""Build docs/data/live.json: games and events for the next two weeks with where to watch.

Runs every 15 minutes in GitHub Actions. Uses ESPN's public scoreboard feeds
(unofficial, no key) plus hand-entered events in data-src/events.txt.
Standard library only.
"""
import json, os, re, time, urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'docs', 'data', 'live.json')
ET = timezone(timedelta(hours=-5))  # schedule math only; times are stored in UTC

# (espn path, label shown on the page, typical length in hours, days ahead to fetch)
LEAGUES = [
    ('football/nfl', 'NFL', 3.5, 14),
    ('football/college-football', 'College football', 3.5, 14),
    ('basketball/nba', 'NBA', 2.5, 7),
    ('basketball/wnba', 'WNBA', 2.25, 7),
    ('basketball/mens-college-basketball', 'College basketball', 2.25, 3),
    ('basketball/womens-college-basketball', "Women's college basketball", 2.25, 3),
    ('hockey/nhl', 'NHL', 2.75, 7),
    ('baseball/mlb', 'MLB', 3.0, 7),
    ('soccer/eng.1', 'Premier League', 2.0, 14),
    ('soccer/usa.1', 'MLS', 2.0, 14),
    ('soccer/uefa.champions', 'Champions League', 2.0, 14),
    ('mma/ufc', 'UFC', 5.0, 30),
]

# Channel or app name (lowercased, as ESPN lists it) -> (streaming services, live TV services)
LIVE = ['yttv', 'hululive', 'fubo', 'sling']
CHAN = {
    'espn': (['espn'], LIVE), 'espn2': (['espn'], LIVE), 'espnu': (['espn'], LIVE), 'espnews': (['espn'], LIVE),
    'abc': (['espn'], LIVE), 'espn+': (['espn'], []), 'espn unlimited': (['espn'], []), 'sec network': (['espn'], LIVE),
    'acc network': (['espn'], LIVE), 'secn': (['espn'], LIVE), 'accn': (['espn'], LIVE), 'disney+': (['disney'], []),
    'nbc': (['peacock'], LIVE), 'peacock': (['peacock'], []), 'nbcsn': (['peacock'], LIVE),
    'cbs': (['paramount'], LIVE), 'paramount+': (['paramount'], []), 'cbs sports network': ([], LIVE), 'cbssn': ([], LIVE),
    'fox': (['fox'], LIVE), 'fs1': (['fox'], LIVE), 'fs2': (['fox'], LIVE), 'big ten network': (['fox'], LIVE), 'btn': (['fox'], LIVE), 'fox one': (['fox'], []),
    'prime video': (['prime'], []), 'amazon prime video': (['prime'], []),
    'netflix': (['netflix'], []),
    'tnt': (['hbo'], LIVE), 'tbs': (['hbo'], LIVE), 'trutv': (['hbo'], LIVE), 'hbo max': (['hbo'], []), 'max': (['hbo'], []),
    'nfl net': (['nflplus'], ['yttv', 'fubo', 'sling']), 'nfl network': (['nflplus'], ['yttv', 'fubo', 'sling']), 'nfl+': (['nflplus'], []),
    'nba tv': (['nba'], ['yttv', 'sling']), 'nba league pass': (['nba'], []),
    'nhl network': ([], ['yttv', 'fubo', 'sling']), 'nhl net': ([], ['yttv', 'fubo', 'sling']),
    'mlb network': ([], ['yttv', 'fubo', 'sling']), 'mlb.tv': (['mlbtv'], []),
    'usa net': ([], LIVE), 'usa network': ([], LIVE),
    'the cw': (['cw'], LIVE), 'cw': (['cw'], LIVE),
    'apple tv': (['apple'], []), 'apple tv+': (['apple'], []), 'mls season pass': (['apple'], []),
    'youtube': (['youtube'], []), 'ion': ([], LIVE),
}
# Out-of-market fallbacks when a game has only local channels
FALLBACK = {'NBA': ['nba'], 'NHL': ['espn'], 'MLB': ['mlbtv'], 'NFL': []}


def get(url, tries=3):
    for a in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'streaming-guide (github.com/anthonytrolio/streaming-guide)'})
            return json.load(urllib.request.urlopen(req, timeout=40))
        except Exception as e:
            print('retry', url, e)
            time.sleep(3 * (a + 1))
    return None


def channels(comp):
    names = []
    for b in comp.get('broadcasts') or []:
        names += b.get('names') or []
    for g in comp.get('geoBroadcasts') or []:
        n = ((g.get('media') or {}).get('shortName') or '').strip()
        if n:
            names.append(n)
    seen = []
    for n in names:
        if n not in seen:
            seen.append(n)
    return seen


def services(names, lg):
    svc, also = [], []
    for n in names:
        m = CHAN.get(n.lower())
        if not m:
            continue
        for s in m[0]:
            if s not in svc:
                svc.append(s)
        for s in m[1]:
            if s not in also:
                also.append(s)
    if not svc and not also:
        svc = list(FALLBACK.get(lg, []))
    also = [s for s in also if s not in svc]
    return svc, also


def espn_events(now):
    out = []
    for path, lg, dur, ahead in LEAGUES:
        extra = '&groups=50' if 'college-basketball' in path else ''
        evs, seen = [], set()
        for k in range(-1, ahead + 1):
            day = (now + timedelta(days=k)).astimezone(ET).strftime('%Y%m%d')
            d = get(f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={day}&limit=300{extra}', tries=2)
            for e in (d or {}).get('events') or []:
                if e.get('id') not in seen:
                    seen.add(e.get('id')); evs.append(e)
            time.sleep(0.15)
        n = 0
        for e in evs:
            comp = (e.get('competitions') or [{}])[0]
            names = channels(comp)
            nat = [x for x in names if x.lower() in CHAN]
            # College games: keep only ones on a channel or app we can point to
            if lg.startswith('College') or lg.startswith("Women's") or lg in ('MLS', 'Champions League', 'Premier League'):
                if not nat:
                    continue
            svc, also = services(names, lg)
            if not svc and not also:
                continue
            st = (e.get('status') or {}).get('type') or {}
            teams = sorted(comp.get('competitors') or [], key=lambda c: c.get('homeAway') != 'away')
            logos = [((c.get('team') or {}).get('logo') or '') for c in teams][:2]
            score = ''
            if st.get('state') in ('in', 'post') and len(teams) == 2 and all('score' in c for c in teams):
                score = ' - '.join(f"{(c.get('team') or {}).get('abbreviation', '')} {c.get('score')}" for c in teams)
            title = e.get('name') or e.get('shortName') or ''
            note = ((comp.get('notes') or [{}])[0] or {}).get('headline') or ''
            if note and lg == 'College football':
                title = f"{note.split(' - ')[0]}: {title}"
            out.append({
                'id': e.get('id'), 'lg': lg, 't': title, 'start': e.get('date'), 'dur': dur,
                'state': st.get('state', 'pre'), 'detail': st.get('shortDetail', ''), 'score': score,
                'net': ', '.join(nat or names[:2]), 'svc': svc, 'also': also,
                'logos': [l for l in logos if l.startswith('https://')],
            })
            n += 1
        print(lg, n)
    return out


def manual_events(now):
    """data-src/events.txt: start(ET, YYYY-MM-DDTHH:MM)|hours|label|title|services|also|image"""
    out = []
    p = os.path.join(ROOT, 'data-src', 'events.txt')
    for line in open(p, encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        d, dur, lg, t, svc, also, img = (line.split('|') + [''] * 7)[:7]
        start = datetime.fromisoformat(d).replace(tzinfo=ET).astimezone(timezone.utc)
        if start + timedelta(hours=float(dur)) < now - timedelta(days=1):
            continue
        out.append({'id': 'm' + re.sub(r'\W', '', d + t)[:40], 'lg': lg, 't': t, 'start': start.strftime('%Y-%m-%dT%H:%MZ'),
                    'dur': float(dur), 'state': 'pre', 'detail': '', 'score': '', 'net': '',
                    'svc': [s for s in svc.split(',') if s], 'also': [s for s in also.split(',') if s], 'img': img, 'manual': 1})
    # WWE Raw: every Monday 8 PM ET on Netflix, next three weeks
    day = now.astimezone(ET).replace(hour=20, minute=0, second=0, microsecond=0)
    for k in range(-1, 22):
        dt = day + timedelta(days=k)
        if dt.weekday() == 0:
            out.append({'id': 'raw' + dt.strftime('%Y%m%d'), 'lg': 'WWE Raw', 't': 'WWE Raw', 'start': dt.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),
                        'dur': 3, 'state': 'pre', 'detail': '', 'score': '', 'net': 'Netflix', 'svc': ['netflix'], 'also': [], 'img': 'img/e802.jpg', 'manual': 1})
    return out


def main():
    now = datetime.now(timezone.utc)
    ev = espn_events(now) + manual_events(now)
    ev.sort(key=lambda x: x['start'])
    old = None
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT))
        except Exception:
            pass
    if not [e for e in ev if not e.get('manual')] and old:
        print('ESPN returned nothing; keeping the previous file')
        return
    json.dump({'updated': now.strftime('%Y-%m-%dT%H:%M:%SZ'), 'events': ev}, open(OUT, 'w'), separators=(',', ':'))
    print('events', len(ev))


if __name__ == '__main__':
    main()
