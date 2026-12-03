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

# ---------- recruiting: high school ratings (matched by athlete id) and transfer portal moves (matched by name + school chain)
import re, unicodedata
def norm(x):
    x = unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", x)
    return re.sub(r"[^a-z]", "", x)

recp = os.path.join(OUT, "recruiting.json")
rec = None
if KEY:
    hs, portal = {}, []
    for yr in range(SEASON - 7, SEASON + 1):
        for r in get("recruiting/players", year=yr) or []:
            aid = pick(r, "athleteId", "athlete_id")
            if aid is None:
                continue
            cur = hs.get(str(aid))
            if cur and (cur.get("year") or 0) >= yr:
                continue
            hs[str(aid)] = dict(year=pick(r, "year") or yr, stars=pick(r, "stars"), rating=pick(r, "rating"), rank=pick(r, "ranking"),
                                school=pick(r, "school"), committed=pick(pick(r, "committedTo", "committed_to") or {}, "name"))
        ents = [x for x in (get("recruiting/portal", year=yr) or [])]
        rated = sorted([e for e in ents if pick(e, "rating") is not None], key=lambda e: -float(pick(e, "rating")))
        rk = {id(e): i + 1 for i, e in enumerate(rated)}
        for e in ents:
            portal.append(dict(year=pick(e, "year") or yr, key=norm(f"{pick(e, 'firstName', 'first_name') or ''}{pick(e, 'lastName', 'last_name') or ''}"),
                               frm=pick(pick(e, "origin") or {}, "name"), to=pick(pick(e, "destination") or {}, "name"),
                               stars=pick(e, "stars"), rating=pick(e, "rating"), rank=rk.get(id(e)), of=len(rated),
                               elig=pick(e, "eligibility"), left=pick(e, "yearsRemaining", "years_remaining")))
    if hs or portal:
        byname = {}
        for e in portal:
            byname.setdefault(e["key"], []).append(e)
        moves = {}
        for aid, b in out.items():
            cand = byname.get(norm(b.get("name")), [])
            if not cand:
                continue
            chain, school = [], b.get("team")
            for e in sorted(cand, key=lambda e: -int(e["year"] or 0)):      # walk back from his current school
                if school and e["to"] == school:
                    chain.append({k: v for k, v in e.items() if k != "key" and v is not None})
                    school = e["frm"]
            if chain:
                moves[aid] = chain
        rec = dict(season=SEASON, hs=hs, portal=moves)
        with open(recp, "w") as f:
            json.dump(rec, f, separators=(",", ":"), sort_keys=True)
        print(f"recruiting: {len(hs)} high school recruits with athlete ids, {len(portal)} portal entries, {len(moves)} roster players with a matched transfer")
if rec is None and os.path.exists(recp):
    rec = json.load(open(recp))
rec = rec or dict(hs={}, portal={})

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
        key = fn[:-5]
        if key in rec["hs"]:
            d["bio"]["hs"] = {k: v for k, v in rec["hs"][key].items() if v is not None}
        if key in rec["portal"]:
            d["bio"]["portal"] = rec["portal"][key]
    else:
        d.pop("bio", None)
    with open(fp, "w") as f:
        json.dump(d, f, separators=(",", ":"), sort_keys=True)
print(f"roster: {len(out)} players{f' from {len(teams)} teams' if teams else ' (previous file)'}; bios added to {hit} of {n} player files")
