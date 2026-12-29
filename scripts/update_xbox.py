#!/usr/bin/env python3
"""
Refresh xbox-data.json from OpenXBL (xbl.io).

Ported from read_xbox.py on the home dashboard. Differences:
  - The API key comes from the XBL_API_KEY environment variable (a GitHub
    repository secret), never from this file, because the repo is public.
  - It writes xbox-data.json instead of patching dashboard.html.
  - TrueAchievements counts come from ta-data.json (written by import_ta.py).
  - Release years come from years.json (edit it by hand, like YEAR_MAP).
  - If nothing changed except the timestamp, it leaves the file alone so the
    repo doesn't get a commit every hour.

Two API calls per run (account + player/titleHistory), same as before.
"""
import json, os, sys, urllib.error, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT     = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT      = os.path.join(ROOT, 'xbox-data.json')
TA_FILE  = os.path.join(ROOT, 'ta-data.json')
TOTALS   = os.path.join(ROOT, 'ach-totals.json')   # achievement counts looked up once per game
MAX_LOOKUPS = 5          # at most this many extra API calls per run
RETRY_DAYS  = 30         # try again after this long if the count came back empty
YEARS    = os.path.join(ROOT, 'years.json')
LA       = ZoneInfo('America/Los_Angeles')

# Never show these
HIDDEN_GAMES = {
    'Fortnite', 'High On Life', 'Fall Guys',
    # Media / app titles with Xbox achievements but no actual games
    'Amazon Video', 'VUDU Movies & TV', 'Netflix', 'YouTube',
    'NFL on Xbox One', 'Movies & TV', 'ESPN', 'Hulu',
    'Groove Music', 'TrueAchievements',
}
MIN_ACHIEVEMENTS = 1  # skip titles with zero progress (pre-loaded but never launched)

# Correct xbl.io abbreviated names. Keep in sync with TA_TO_DASH in import_ta.py.
NAME_MAP = {
    'Scene It?®':     'Scene It? Bright Lights! Big Screen!',
    'Scene It? BOS!': 'Scene It? Box Office Smash!',
    'Scene It? LCA':  'Scene It? Lights, Camera, Action',
}

def load_json(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default

class RateLimited(Exception):
    """OpenXBL said to slow down. Not an error worth an email: the next run tries again."""

def xbl_get(path, key):
    req = urllib.request.Request(f'https://xbl.io/api/v2/{path}', headers={
        'X-Authorization': key,
        'Accept-Language': 'en-US',
        'User-Agent':      'xbox-page/1.0',
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise RateLimited(e.headers.get('Retry-After', 300))
        raise
    if isinstance(data, dict) and data.get('code') == 429:
        raise RateLimited((data.get('content') or {}).get('periodInSeconds', 300) if isinstance(data.get('content'), dict) else 300)
    return data

def lookup_total(title_id, key, name=''):
    """Count a game's achievements from OpenXBL. Returns 0 if unknown
    (Xbox 360 titles return nothing from this endpoint)."""
    data = xbl_get(f'achievements/title/{title_id}', key)
    if not isinstance(data, dict):
        return 0
    body = data.get('content') if isinstance(data.get('content'), dict) else data
    total = (body.get('pagingInfo') or {}).get('totalRecords') or 0
    if not total:
        total = len(body.get('achievements') or [])
    if not total:
        # Log only the response's field names, to see its shape in the Actions log.
        print(f'[xbox] no count for {name}; fields: {sorted(data.keys())}'
              + (f' / content: {sorted(body.keys())}' if body is not data else ''))
    return int(total or 0)

def https(url):
    return 'https://' + url[7:] if url and url.startswith('http://') else (url or '')

def format_last_played(iso):
    if not iso:
        return ''
    try:
        dt    = datetime.fromisoformat(iso.replace('Z', '+00:00')).astimezone(LA)
        delta = datetime.now(LA) - dt
        if   delta.days == 0: return 'Today'
        elif delta.days == 1: return 'Yesterday'
        elif delta.days <  7: return f'{delta.days}d ago'
        elif delta.days < 30: return f'{delta.days // 7}w ago'
        else:                 return f'{delta.days // 30}mo ago'
    except ValueError:
        return ''

def main():
    key = os.environ.get('XBL_API_KEY', '').strip()
    if not key:
        # Not set up yet: skip quietly instead of failing (and emailing) every hour.
        print('[xbox] XBL_API_KEY is not set; skipping')
        return

    try:
        profile_raw = xbl_get('account', key)
        titles_raw  = xbl_get('player/titleHistory', key)
    except RateLimited as e:
        print(f'[xbox] OpenXBL rate limit ({e}s window); keeping the current data, next run tries again')
        return
    except Exception as e:
        sys.exit(f'[xbox] fetch error: {e}')

    ta    = load_json(TA_FILE, {})
    years = load_json(YEARS, {})
    old   = load_json(OUT, {})
    totals = load_json(TOTALS, {})
    lookups = 0
    today = datetime.now(LA).date()

    users    = profile_raw.get('content', {}).get('profileUsers', [{}])
    settings = {s['id']: s['value'] for s in users[0].get('settings', [])} if users else {}

    games = []
    for t in titles_raw.get('content', {}).get('titles', []):
        if t.get('type') != 'Game':
            continue
        if not (t.get('titleHistory') or {}).get('visible', True):
            continue
        name = NAME_MAP.get(t.get('name', ''), t.get('name', ''))
        if name in HIDDEN_GAMES:
            continue
        ach = t.get('achievement') or {}
        if ach.get('currentAchievements', 0) < MIN_ACHIEVEMENTS:
            continue
        gp   = t.get('gamePass') or {}
        tad  = ta.get(name) or ta.get(name.replace('\u2019', "'")) or {}
        # No TrueAchievements count yet: fall back to OpenXBL's own count,
        # looked up once per game and saved in ach-totals.json.
        x360_only = set(t.get('devices') or []) == {'Xbox360'}   # this lookup never works for 360 games
        if not tad.get('ta_total') and t.get('titleId') and not x360_only:
            tid  = str(t['titleId'])
            seen = totals.get(tid) or {}
            stale = True
            if seen.get('checked'):
                try:
                    stale = (today - datetime.fromisoformat(seen['checked']).date()).days >= RETRY_DAYS
                except ValueError:
                    pass
            if (not seen.get('total')) and stale and lookups < MAX_LOOKUPS:
                lookups += 1
                try:
                    seen = {'name': name, 'total': lookup_total(tid, key, name), 'checked': today.isoformat()}
                except RateLimited:
                    lookups = MAX_LOOKUPS          # stop looking up this run; try again next time
                    seen = totals.get(tid) or {}
                except Exception as e:
                    print(f'[xbox] count lookup failed for {name}: {e}', file=sys.stderr)
                    seen = {'name': name, 'total': 0, 'checked': today.isoformat()}
                totals[tid] = seen
            if seen.get('total'):
                tad = {'ta_total': seen['total'], 'ta_earned': 0, 'ta_synced': None}
        games.append({
            'name':        name,
            'image':       https(t.get('displayImage', '')),
            'last_played': format_last_played((t.get('titleHistory') or {}).get('lastTimePlayed')),
            'gs_earned':   ach.get('currentGamerscore', 0),
            'gs_total':    ach.get('totalGamerscore', 0),
            'xbl_pct':     ach.get('progressPercentage', 0),
            'xbl_earned':  ach.get('currentAchievements', 0),
            'ta_total':    tad.get('ta_total', 0),
            'ta_earned':   tad.get('ta_earned', 0),
            'ta_synced':   tad.get('ta_synced'),
            'game_pass':   gp.get('isGamePass', False),
            'year':        years.get(name),
        })
    if games:
        games[0]['now_playing'] = True   # xbl.io lists the most recent game first

    data = {
        'gamertag':   settings.get('ModernGamertag') or settings.get('Gamertag', 'XBOX'),
        'gamerscore': int(settings.get('Gamerscore', 0) or 0),
        'avatar':     https(settings.get('GameDisplayPicRaw', '')),
        'games':      games,
        'generated':  datetime.now(LA).strftime('%-I:%M %p, %b %-d'),
    }
    if not games:
        sys.exit('[xbox] no games returned; keeping the old file')

    if lookups:
        with open(TOTALS, 'w', encoding='utf-8') as f:
            json.dump(totals, f, ensure_ascii=False, indent=1)

    same = {k: v for k, v in old.items() if k != 'generated'} == \
           {k: v for k, v in data.items() if k != 'generated'}
    if same:
        print('[xbox] no change')
        return
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"[xbox] {data['gamertag']} · {data['gamerscore']:,} GS · {len(games)} games")

if __name__ == '__main__':
    main()
