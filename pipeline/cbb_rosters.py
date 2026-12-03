"""
Roster details for the player pages: jersey, position, height, weight, hometown, birth date, seasons.

CBBD_KEY=... python3 -I pipeline/cbb_rosters.py <site data/cbb dir>

Pulls /teams/roster for the current season once a day and writes data/cbb/roster.json keyed by
athlete id, the same id the box scores use, then copies each player's entry into his own
data/cbb/players/<id>.json as "bio", so a player page loads only its own few hundred bytes.
A failed pull leaves yesterday's roster.json in place, and the bios are still copied from it.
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


teams = get("teams/roster", season=SEASON) if KEY else None
if not teams:
    print("roster pull skipped or empty; using the previous roster.json")

out = {}
for t in teams or []:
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

rp = os.path.join(OUT, "roster.json")
if out:
    with open(rp, "w") as f:
        json.dump(dict(season=SEASON, players=out), f, separators=(",", ":"), sort_keys=True)
elif os.path.exists(rp):
    out = json.load(open(rp))["players"]

pdir = os.path.join(OUT, "players")
hit = n = 0
for fn in os.listdir(pdir) if os.path.isdir(pdir) else []:
    if not fn[:-5].isdigit() or not fn.endswith(".json"):
        continue
    n += 1
    fp = os.path.join(pdir, fn)
    d = json.load(open(fp))
    b = out.get(fn[:-5])
    if b:
        hit += 1
        d["bio"] = {k: v for k, v in b.items() if v is not None}
    else:
        d.pop("bio", None)
    with open(fp, "w") as f:
        json.dump(d, f, separators=(",", ":"), sort_keys=True)
print(f"roster: {len(out)} players{f' from {len(teams)} teams' if teams else ' (previous file)'}; bios added to {hit} of {n} player files")
