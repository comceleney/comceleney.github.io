"""
Roster details for the player pages: jersey, position, height, weight, hometown, birth date, seasons.

CBBD_KEY=... python3 -I pipeline/cbb_rosters.py <site data/cbb dir>

Pulls /teams/roster for the current season once a day and writes data/cbb/roster.json keyed by
athlete id, the same id the box scores use. A failed pull leaves yesterday's file in place.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

KEY = os.environ.get("CBBD_KEY")
OUT = sys.argv[1]
SEASON = 2027            # 2026-27 (CBBD labels seasons by the spring year)
BASE = "https://api.collegebasketballdata.com"


def get(path, **params):
    url = f"{BASE}/{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {KEY}", "Accept": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(5 * (attempt + 1)); continue
            print(f"  ! {e.code} on {path}: {e.read()[:200]!r}"); return None
        except Exception as e:
            print(f"  ! {e} on {path}"); time.sleep(2)
    return None


def pick(d, *keys):
    for k in keys:
        if isinstance(d, dict) and d.get(k) not in (None, ""):
            return d[k]
    return None


if not KEY:
    sys.exit("roster pull skipped: no CBBD_KEY")
teams = get("teams/roster", season=SEASON)
if not teams:
    sys.exit("roster pull returned nothing; keeping the previous roster.json")

out = {}
for t in teams:
    for p in t.get("players") or []:
        aid = pick(p, "id", "athleteId")
        if aid is None:
            continue
        ht = pick(p, "hometown") or {}
        out[str(aid)] = dict(
            name=pick(p, "name"), first=pick(p, "firstName", "first_name"), last=pick(p, "lastName", "last_name"),
            jersey=pick(p, "jersey"), pos=pick(p, "position"), ht=pick(p, "height"), wt=pick(p, "weight"),
            city=pick(ht, "city"), state=pick(ht, "state"), country=pick(ht, "country"),
            lat=pick(ht, "latitude"), lon=pick(ht, "longitude"), fips=pick(ht, "countyFips", "county_fips"),
            dob=pick(p, "dateOfBirth", "date_of_birth"), start=pick(p, "startSeason", "start_season"),
            end=pick(p, "endSeason", "end_season"), team=t.get("team"))

with open(os.path.join(OUT, "roster.json"), "w") as f:
    json.dump(dict(season=SEASON, players=out), f, separators=(",", ":"), sort_keys=True)
idx_p = os.path.join(OUT, "players", "index.json")
if os.path.exists(idx_p):
    idx = json.load(open(idx_p))
    hit = sum(1 for a in idx if a in out)
    print(f"roster: {len(out)} players from {len(teams)} teams; {hit} of {len(idx)} player pages matched")
else:
    print(f"roster: {len(out)} players from {len(teams)} teams")
