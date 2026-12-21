"""Nightly: rebuild docs/data/titles.json (shows + movies) and docs/data/extras.json.

Shows come from TVmaze (free, credit required), season counts and movies from
Wikidata (CC0). If a source fails, the previous data is kept.
Standard library only.
"""
import json, os, re, time, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'docs', 'data')
CACHE = os.path.join(ROOT, 'data-src', 'cache')
UA = {'User-Agent': 'streaming-guide (github.com/anthonytrolio/streaming-guide)'}
TODAY = datetime.now(timezone.utc).strftime('%Y-%m-%d')
IMG_PREFIX = 'https://static.tvmaze.com/uploads/images/medium_portrait/'


def get(url, timeout=60, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def sparql(q):
    for a in range(4):
        try:
            r = get('https://query.wikidata.org/sparql', timeout=180, data=urllib.parse.urlencode({'query': q, 'format': 'json'}).encode(),
                    headers={'Accept': 'application/sparql-results+json'})
            time.sleep(65)  # Wikidata asks bots to go slowly
            return r['results']['bindings']
        except Exception as e:
            print('wikidata retry', e)
            time.sleep(70)
    return None


NETMAP = {
    'Netflix': ['netflix'], 'Prime Video': ['prime'], 'Amazon Prime Video': ['prime'], 'Amazon Freevee': ['prime'], 'Hulu': ['hulu'],
    'HBO': ['hbo'], 'HBO Max': ['hbo'], 'Max': ['hbo'], 'Cinemax': ['hbo'],
    'Paramount+': ['paramount'], 'Paramount+ with Showtime': ['paramount'], 'Showtime': ['paramount'], 'CBS': ['paramount'], 'CBS All Access': ['paramount'],
    'Nickelodeon': ['paramount'], 'Nick Jr.': ['paramount'], 'MTV': ['paramount'], 'Comedy Central': ['paramount'], 'BET': ['paramount'], 'BET+': ['paramount'],
    'VH1': ['paramount'], 'Paramount Network': ['paramount'], 'TV Land': ['paramount'], 'Smithsonian Channel': ['paramount'], 'CMT': ['paramount'],
    'Apple TV': ['apple'], 'Apple TV+': ['apple'],
    'Disney+': ['disney'], 'Disney Channel': ['disney'], 'Disney XD': ['disney'], 'DisneyNOW': ['disney'], 'Disney Junior': ['disney'],
    'National Geographic': ['disney', 'hulu'], 'National Geographic Wild': ['disney', 'hulu'],
    'ABC': ['hulu'], 'FX': ['hulu', 'disney'], 'FXX': ['hulu', 'disney'], 'Freeform': ['hulu'], 'ESPN': ['espn'], 'ESPN+': ['espn'],
    'NBC': ['peacock'], 'Bravo': ['peacock'], 'USA Network': ['peacock'], 'Syfy': ['peacock'], 'E!': ['peacock'], 'Oxygen True Crime': ['peacock'],
    'Peacock': ['peacock'], 'CNBC': ['peacock'], 'MSNBC': ['peacock'], 'MS NOW': ['peacock'],
    'FOX': ['hulu', 'fox'], 'Fox News Channel': ['fox'], 'FS1': ['fox'],
    'Discovery': ['hbo'], 'Investigation Discovery': ['hbo'], 'TLC': ['hbo'], 'HGTV': ['hbo'], 'Food Network': ['hbo'], 'Travel Channel': ['hbo'],
    'Animal Planet': ['hbo'], 'Science': ['hbo'], 'Magnolia Network': ['hbo'], 'discovery+': ['hbo'], 'Cooking Channel': ['hbo'], 'CNN': ['hbo'],
    'TNT': ['hbo'], 'TBS': ['hbo'], 'truTV': ['hbo'], 'Cartoon Network': ['hbo'], 'Adult Swim': ['hbo'], 'Destination America': ['hbo'],
    'MotorTrend': ['hbo'], 'AHC': ['hbo'], 'Oprah Winfrey Network': ['hbo'],
    'The CW': ['cw'], 'YouTube': ['youtube'], 'YouTube Premium': ['youtube'], 'PBS': ['pbs'], 'PBS Kids': ['pbs'],
    'A&E': ['philo'], 'History': ['philo'], 'Lifetime': ['philo'], 'FYI': ['philo'],
    'AMC': ['amcplus'], 'AMC+': ['amcplus'], 'IFC': ['amcplus'], 'Sundance TV': ['amcplus'], 'BBC America': ['amcplus'], 'WE tv': ['amcplus'], 'Shudder': ['amcplus'],
    'Acorn TV': ['acorn'], 'BritBox': ['britbox'], 'STARZ': ['starz'], 'MGM+': ['mgmplus'], 'Epix': ['mgmplus'],
    'Hallmark Channel': ['hallmark'], 'Hallmark Mystery': ['hallmark'], 'Hallmark+': ['hallmark'], 'Crunchyroll': ['crunchyroll'],
    'Tubi': ['tubi'], 'The Roku Channel': ['roku'], 'Pluto TV': ['pluto'],
}
STREAM_ORIG = {'Netflix', 'Prime Video', 'Amazon Prime Video', 'Amazon Freevee', 'Hulu', 'HBO', 'HBO Max', 'Max', 'Cinemax', 'Paramount+',
               'Paramount+ with Showtime', 'Showtime', 'CBS All Access', 'Apple TV', 'Apple TV+', 'Disney+', 'Peacock', 'STARZ', 'MGM+', 'AMC+',
               'YouTube', 'YouTube Premium', 'discovery+', 'Crunchyroll', 'Acorn TV', 'BritBox', 'Tubi', 'The Roku Channel', 'Hallmark+', 'ESPN+', 'Shudder'}


def tvmaze_shows():
    shows, page = [], 0
    while True:
        try:
            d = get(f'https://api.tvmaze.com/shows?page={page}', timeout=40)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                break
            if e.code == 429:
                time.sleep(5); continue
            raise
        for s in d:
            if s.get('language') != 'English' or s.get('type') == 'Sports':
                continue
            net, wc = s.get('network'), s.get('webChannel')
            ctry = ((net or {}).get('country') or (wc or {}).get('country') or {}).get('code')
            if ctry not in ('US', None):
                continue
            shows.append(s)
        page += 1
        time.sleep(0.4)
    print('tvmaze pages', page, 'english US shows', len(shows))
    return shows


def next_episodes():
    nxt = {}
    try:
        for e in get('https://api.tvmaze.com/schedule/full', timeout=180):
            sid = ((e.get('_embedded') or {}).get('show') or {}).get('id')
            a = e.get('airdate') or ''
            if not sid or a < TODAY:
                continue
            if sid not in nxt or a < nxt[sid][0]:
                nxt[sid] = (a, e.get('season'), e.get('number') == 1)
    except Exception as e:
        print('schedule failed', e)
    return nxt


def build_shows():
    shows = tvmaze_shows()
    nxt = next_episodes()
    seasons = {}
    r = sparql('SELECT ?tvm (MAX(?n) AS ?s) WHERE { ?x wdt:P8600 ?tvm . ?x wdt:P2437 ?n . } GROUP BY ?tvm')
    for b in r or []:
        try:
            seasons[b['tvm']['value']] = int(float(b['s']['value']))
        except Exception:
            pass
    rows = []
    for s in shows:
        w = s.get('weight') or 0
        n = nxt.get(s['id'])
        if w < 40 or (w < 75 and not n):
            continue
        net, wc = s.get('network'), s.get('webChannel')
        home = (wc or {}).get('name') or (net or {}).get('name') or ''
        svc = NETMAP.get(home) or (NETMAP.get((net or {}).get('name', '')) if net else None) or []
        conf = home in STREAM_ORIG or (s.get('status') == 'Running' and svc)
        img = ((s.get('image') or {}).get('medium') or '')
        img = img[len(IMG_PREFIX):] if img.startswith(IMG_PREFIX) else ''
        st = {'Running': 'r', 'Ended': 'e', 'To Be Determined': 't', 'In Development': 'd'}.get(s.get('status'), '')
        rows.append((w, [s['name'], 0, (s.get('premiered') or '')[:4], (s.get('ended') or '')[:4] if st == 'e' else '',
                         seasons.get(str(s['id'])) or '', ' '.join(s.get('genres') or []).lower() + ('' if (s.get('type') or '') == 'Scripted' else ' ' + (s.get('type') or '').lower()),
                         home, ','.join(svc if conf else []), ','.join([] if conf else svc),
                         f"{n[0]}|{n[1] or ''}|{'p' if n[2] else ''}" if n else '', st, img]))
    rows.sort(key=lambda x: -x[0])
    return [r for _, r in rows]


STU = {'disney': ['Walt Disney Pictures', 'Pixar', 'Marvel Studios', 'Lucasfilm', 'Disney+', 'Walt Disney Animation Studios', 'Walt Disney Studios Motion Pictures', 'Marvel Entertainment'],
       'netflix': ['Netflix', 'Netflix Animation'], 'prime': ['Amazon MGM Studios', 'Amazon Prime Video', 'Amazon Studios'],
       'apple': ['Apple TV+', 'Apple Original Films', 'Apple Studios', 'Apple TV'], 'hbo': ['HBO Films', 'HBO Max', 'Max'],
       'hulu': ['Hulu', 'Searchlight Pictures', '20th Century Studios'], 'peacock': ['Universal Pictures', 'Focus Features', 'DreamWorks Animation', 'Illumination'],
       'paramount': ['Paramount Pictures', 'Paramount+', 'Nickelodeon Movies', 'Paramount Animation'],
       'hbo2': ['Warner Bros. Pictures', 'Warner Bros. Entertainment', 'New Line Cinema'], 'starz': ['Lionsgate Films', 'Lionsgate', 'Summit Entertainment']}
SURE = {'disney', 'netflix', 'prime', 'apple', 'hbo'}
NOT_STUDIO = {'Netflix', 'Disney+', 'Amazon Prime Video', 'HBO Max', 'Max', 'Starz Entertainment', 'Fandango', 'Microsoft Store', 'Xfinity Streampix'}


def build_movies():
    films = {}
    for a, b in [(1960, 1985), (1986, 1999), (2000, 2009), (2010, 2017), (2018, 2030)]:
        r = sparql(f'''SELECT ?f ?l ?d ?sl (GROUP_CONCAT(DISTINCT ?gl;separator="|") AS ?gs) (GROUP_CONCAT(DISTINCT ?xl;separator="|") AS ?xs) WHERE {{
 ?f wdt:P31 wd:Q11424; wdt:P495 wd:Q30; wikibase:sitelinks ?sl . FILTER(?sl >= 22)
 ?f wdt:P577 ?d . FILTER(YEAR(?d) >= {a} && YEAR(?d) <= {b})
 ?f rdfs:label ?l FILTER(LANG(?l)="en")
 OPTIONAL {{ ?f wdt:P136 ?g . ?g rdfs:label ?gl FILTER(LANG(?gl)="en") }}
 OPTIONAL {{ ?f wdt:P750|wdt:P272 ?x . ?x rdfs:label ?xl FILTER(LANG(?xl)="en") }}
}} GROUP BY ?f ?l ?d ?sl''')
        if r is None:
            return None
        for b2 in r:
            fid, d = b2['f']['value'], b2['d']['value'][:10]
            if fid not in films or d < films[fid]['d']:
                films[fid] = {'d': d, 'b': b2}
    rows = []
    for v in films.values():
        b, y = v['b'], int(v['d'][:4])
        comp = [c for c in b.get('xs', {}).get('value', '').split('|') if c]
        gen = sorted({re.sub(r' (film|movie)s?$', '', g).lower() for g in b.get('gs', {}).get('value', '').split('|') if g})
        svc, lk = [], []
        for k, names in STU.items():
            if any(c in names for c in comp):
                key = 'hbo' if k == 'hbo2' else k
                if k in SURE and not (k == 'netflix' and y < 2015) and not (k == 'prime' and y < 2017) and not (k == 'apple' and y < 2019):
                    svc.append(key)
                elif y >= 2021:
                    lk.append(key)
        studio = next((c for c in comp if c not in NOT_STUDIO), '')
        rows.append((int(b['sl']['value']), [b['l']['value'], 1, str(y), '', '', ' '.join(gen[:4]), studio, ','.join(dict.fromkeys(svc)),
                                            ','.join(k for k in dict.fromkeys(lk) if k not in svc), v['d'] + '||p' if v['d'] > TODAY else '', '', '']))
    rows.sort(key=lambda x: -x[0])
    return [r for _, r in rows]


def main():
    os.makedirs(CACHE, exist_ok=True)
    out = os.path.join(DATA, 'titles.json')
    old = json.load(open(out)) if os.path.exists(out) else []
    try:
        shows = build_shows()
    except Exception as e:
        print('shows failed', e); shows = None
    movies = build_movies()
    if shows is None:
        shows = [r for r in old if r[1] == 0]
    if movies is None:
        print('movies failed, keeping previous'); movies = [r for r in old if r[1] == 1]
    if len(shows) < 1000:
        print('too few shows, keeping previous'); shows = [r for r in old if r[1] == 0]
    json.dump(shows + movies, open(out, 'w'), separators=(',', ':'), ensure_ascii=False)
    print('titles', len(shows), len(movies))
    src = os.path.join(ROOT, 'data-src')
    json.dump({'updated': TODAY, 'curated': open(os.path.join(src, 'catalog.txt'), encoding='utf-8').read().strip(),
               'premieres': open(os.path.join(src, 'premieres.txt'), encoding='utf-8').read().strip()},
              open(os.path.join(DATA, 'extras.json'), 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
