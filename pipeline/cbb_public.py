"""
Public college basketball board for comceleney.github.io.

python3 -I cbb_public.py <model dir> <cbb_data dir> <site data/cbb dir>

Writes into the site's data/cbb folder:
  board.json      all-D-I board: per-game value vs an average opponent on a neutral floor
  slates/D.json   today's projections, sealed: written once per date, never overwritten
  seals.json      SHA-256 and UTC time of each sealed slate
  grades.json     each past sealed slate graded against the box scores, in the scoring it was sealed with

Only games that have not started are sealed. A slate whose hash no longer matches its seal is never graded.
"""
import hashlib, json, os, sys
import numpy as np
import pandas as pd

MODEL_DIR, CBB, OUT = sys.argv[1:4]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cbb_core as C

D, M = C.setup(MODEL_DIR)
SLATE_MIN_PPLAY, SLATE_MIN_MIN = 0.8, 15.0
BOARD_N = 300
MODEL = "cbb-fantasy v2 + shooting splits"
NOW = pd.Timestamp.now(tz="UTC")
TODAY = NOW.tz_convert("America/New_York").normalize().tz_localize(None)
day = TODAY.strftime("%Y-%m-%d")
os.makedirs(os.path.join(OUT, "slates"), exist_ok=True)
QC = json.load(open(os.path.join(HERE, "cbb_quantiles.json")))
QE, QQ = np.array(QC["edges"]), np.array(QC["q"])
POS = {"G": "G", "PG": "G", "SG": "G", "F": "F", "SF": "F", "PF": "F", "C": "C"}


def jload(name, default):
    p = os.path.join(OUT, name)
    return json.load(open(p)) if os.path.exists(p) else default


def jdump(name, obj):
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(obj, f, separators=(",", ":"), sort_keys=True)


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def pos(x):
    return POS.get(str(x).upper(), "") if isinstance(x, str) else ""


def r1(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 1)


def bands(p):
    i = np.digitize(p, QE)
    return np.maximum(p + QQ[i, 0], 0), p + QQ[i, 2]


L, T, G = C.load(CBB, D)
ctx = C.fit(L, T, TODAY, M)
H, season, av = ctx["H"], ctx["season"], ctx["av"]
D1PUB = set(pd.concat([G.loc[G.homeConference.notna(), "homeTeamId"], G.loc[G.awayConference.notna(), "awayTeamId"]]).astype(int))
last = H.sort_values("date").drop_duplicates("aid", keep="last").set_index("aid")

# ---------- today's slate
side = C.games_on(G, TODAY, ctx["d1"], only_unstarted_after=NOW)
pg = C.candidates(ctx, side)
slate = []
if len(pg):
    pr = C.project(ctx, pg, M)
    pr["p10"], pr["p90"] = bands(pr.p_fp.values)
    sel = pr[(pr.p_play >= SLATE_MIN_PPLAY) & (pr.p_min >= SLATE_MIN_MIN) & pr.teamId.isin(D1PUB)].sort_values("p_fp", ascending=False)
    for r in sel.itertuples():
        lr = last.loc[r.aid]
        slate.append(dict(aid=int(r.aid), name=lr["name"], team=lr["team"], pos=pos(lr["pos"]),
                          opp=("vs " if r.home else ("n " if r.neutral else "at ")) + str(r.opp), gameId=int(r.gameId),
                          tip=r.tip, p_play=round(float(r.p_play), 2), p_min=r1(r.p_min), proj=r1(r.p_fp),
                          p10=r1(r.p10), p90=r1(r.p90), base=r1(season.fpg.get(r.aid)), gp=int(season.gp.get(r.aid, 0)),
                          stats=[r1(getattr(r, "p_" + k)) for k in C.STATS]))

# ---------- seal today's slate (write once)
seals = jload("seals.json", {})
# A day already sealed under a different scoring gets a second slate, "<day>b"; the first is never touched.
key = day + "b" if day in seals and seals[day].get("scoring") != C.SC_LABEL else day
spath = os.path.join(OUT, "slates", key + ".json")
if slate and key not in seals and not os.path.exists(spath):
    with open(spath, "w") as f:
        json.dump(dict(date=day, key=key, sealed_at=NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), model=MODEL, scoring=C.SC_LABEL,
                       stat_order=C.STATS, ranges=f"80% ranges calibrated {QC['calibrated_on']}",
                       rule=f"p_play >= {SLATE_MIN_PPLAY} and projected minutes >= {SLATE_MIN_MIN}, games not yet started",
                       players=slate), f, separators=(",", ":"), sort_keys=True)
    seals[key] = dict(sha256=sha(spath), sealed_at=NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), n=len(slate), scoring=C.SC_LABEL)
jdump("seals.json", seals)

# ---------- grade every past sealed slate whose games are all final, in the scoring it was sealed with
grades = jload("grades.json", {})
played = L.set_index(["gameId", "aid"])
final_ids = set(G[G.status == "final"].id)
for d, s in sorted(seals.items()):
    if d[:10] >= day or d in grades:
        continue
    p = os.path.join(OUT, "slates", d + ".json")
    if not os.path.exists(p) or sha(p) != s["sha256"]:
        grades[d] = dict(status="broken seal"); continue
    sl = json.load(open(p))
    rows = sl["players"]
    if not rows or any(r["gameId"] not in final_ids for r in rows):
        continue
    col = "fp3" if sl.get("scoring") == C.SC_LABEL else "fp"
    g = []
    for r in rows:
        k = (r["gameId"], r["aid"])
        mins = float(played.loc[k, "min"]) if k in played.index else 0.0
        if mins > 0:
            g.append((r["proj"], r["p10"], r["p90"], r["base"], float(played.loc[k, col])))
    if not g:
        continue
    a = np.array(g, dtype=float)
    ok = ~np.isnan(a[:, 3])
    err, berr = a[:, 0] - a[:, 4], a[ok, 3] - a[ok, 4]
    grades[d] = dict(status="graded", scoring=sl.get("scoring", ""), n=len(rows), played=len(g), dnp=len(rows) - len(g),
                     mae=round(float(np.abs(err).mean()), 2), base_mae=round(float(np.abs(berr).mean()), 2),
                     rmse=round(float(np.sqrt((err ** 2).mean())), 2), base_rmse=round(float(np.sqrt((berr ** 2).mean())), 2),
                     bias=round(float(err.mean()), 2), cover=round(float(((a[:, 4] >= a[:, 1]) & (a[:, 4] <= a[:, 2])).mean()), 3))
jdump("grades.json", grades)

# ---------- season board: neutral floor, average opponent
st = ctx["st"]
neu = pd.DataFrame(dict(aid=st.index, teamId=st.teamId.values, oppId=-1, home=False, neutral=True))
en = C.expand(pd.concat([neu.reset_index(drop=True), M.project_games(st, neu, ctx["R"], ctx["P"]).reset_index(drop=True)], axis=1), ctx)
b = en.join(season, on="aid").join(last[["name", "team", "pos"]], on="aid")
b["p_play_n"] = b.aid.map(av.drop_duplicates("aid", keep="last").set_index("aid").p_play)
b = b[(b.gp >= 3) & (b.mpg >= 10) & b.teamId.isin(D1PUB)].sort_values("p_fp", ascending=False).head(BOARD_N)
today_proj = {r["aid"]: r for r in slate}

# movement since the most recent earlier day, only when that board used the same scoring
old = jload("board.json", None)
if old and old.get("as_of", day) < day and "aid" in old.get("cols", []):
    jdump("board_prev.json", old)
prev = jload("board_prev.json", None)
pidx = {}
if prev and prev.get("as_of", day) < day and prev.get("scoring_label") == C.SC_LABEL:
    for row in prev["rows"]:
        r = dict(zip(prev["cols"], row)); pidx[r["aid"]] = r
NAMES = dict(pts="points", reb="rebounds", ast="assists", stl="steals", blk="blocks", to="turnovers",
             fg3m="threes", fgm="field goals made", fga="field goal attempts", ftm="free throws made", fta="free throw attempts")


def why(cur, old):
    if old is None:
        return None, None, "New to the top 300"
    dv = cur["value"] - old["value"]
    parts = sorted(((abs(C.SC[k] * (cur[k] - old[k])), k, cur[k] - old[k]) for k in C.STATS if k in old), reverse=True)
    bits = []
    if abs(cur["min"] - old["min"]) >= 1.5:
        bits.append(f"minutes {'up' if cur['min'] > old['min'] else 'down'} {abs(cur['min'] - old['min']):.1f}")
    for size, k, d in parts[:2]:
        if size >= 0.5:
            bits.append(f"{NAMES[k]} {'+' if d > 0 else '-'}{abs(d):.1f}")
    return old["rank"], round(dv, 1), ("; ".join(bits) if bits else "small changes across the line")


# schedule strip and data checks
days7 = [TODAY + pd.Timedelta(days=i) for i in range(7)]
up = G[(G.date >= days7[0]) & (G.date <= days7[-1])]
cnt = pd.concat([up[["date", "homeTeamId"]].rename(columns={"homeTeamId": "t"}), up[["date", "awayTeamId"]].rename(columns={"awayTeamId": "t"})]).groupby(["t", "date"]).size()
cols = "rank name team pos value min pts reb ast stl blk to season_fpg gp p_play today aid".split()
board = []
for i, r in enumerate(b.itertuples(), 1):
    t = today_proj.get(int(r.aid))
    board.append([i, r.name, r.team, pos(r.pos), r1(r.p_fp), r1(r.p_min), r1(r.p_pts), r1(r.p_reb), r1(r.p_ast), r1(r.p_stl),
                  r1(r.p_blk), r1(r.p_to), r1(r.fpg), int(r.gp), round(float(r.p_play_n), 2) if pd.notna(r.p_play_n) else None,
                  (t["opp"] + " · " + str(t["proj"])) if t else "", int(r.aid)])
for row, r in zip(board, b.itertuples()):
    cur = dict(zip(cols, row)); cur.update({k: r1(getattr(r, "p_" + k)) for k in C.STATS})
    pr_, dv, w = why(cur, pidx.get(cur["aid"])) if pidx else (None, None, None)
    row += [pr_, dv, w, "".join(str(int(cnt.get((r.teamId, d), 0))) for d in days7),
            r1(r.p_fg3m), r1(r.p_fgm), r1(r.p_fga), r1(r.p_ftm), r1(r.p_fta)]
cols += ["prev_rank", "d_value", "why", "sched7", "fg3m", "fgm", "fga", "ftm", "fta"]
yday = TODAY - pd.Timedelta(days=1)
fin_y = set(G[(G.date == yday) & (G.status == "final") & (G.homeTeamId.isin(D1PUB) | G.awayTeamId.isin(D1PUB))].id)
box_y = set(L[L.date == yday].gameId) & fin_y
warnings = []
if fin_y and len(box_y) < 0.9 * len(fin_y):
    warnings.append(f"Box scores are missing for {len(fin_y) - len(box_y)} of {len(fin_y)} games from {yday.strftime('%b. %-d')}. Some projections may not reflect the latest games.")
done = L[L["min"] > 0].date.max()
jdump("board.json", dict(updated=NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), as_of=day, games_in_data=int(H.gameId.nunique()),
                         data_through=done.strftime("%Y-%m-%d") if pd.notna(done) else None, warnings=warnings,
                         sources=["CollegeBasketballData.com box scores, schedules and team stats"], model=MODEL, slate_key=key if key in seals else None,
                         scoring=C.SC, scoring_label=C.SC_LABEL, stat_order=C.STATS, prev_as_of=prev["as_of"] if pidx else None,
                         ranges=QC["calibrated_on"], cols=cols, rows=board))
# ---------- weekly view: every scheduled game this fantasy week (Mon-Sun) and next, projected game by game
def week_bounds(d):
    end = d + pd.Timedelta(days=(6 - d.weekday()))
    return d, end, end + pd.Timedelta(days=1), end + pd.Timedelta(days=7)


w0s, w0e, w1s, w1e = week_bounds(TODAY)
fut = []
for i in range((w1e - TODAY).days + 1):
    dd = TODAY + pd.Timedelta(days=i)
    sd = C.games_on(G, dd, ctx["d1"], only_unstarted_after=NOW if i == 0 else None)
    if i > 0:
        sd = sd[sd.gameId.isin(G[(G.date == dd) & (G.status == "scheduled")].id)]
    if not len(sd):
        continue
    cg = C.candidates(ctx, sd)
    if not len(cg):
        continue
    pj = C.project(ctx, cg, M)
    pj["p10"], pj["p90"] = bands(pj.p_fp.values)
    pj["date"] = dd
    fut.append(pj[["aid", "teamId", "gameId", "date", "opp", "home", "neutral", "p_play", "p_min", "p_fp", "p10", "p90"]])
weeks = []
if fut:
    F = pd.concat(fut)
    F = F[F.teamId.isin(D1PUB) & (F.p_min >= 8)]
    F["sd"] = (F.p90 - F.p10) / 2.563
    for label, a0, a1 in [("This week", w0s, w0e), ("Next week", w1s, w1e)]:
        W_ = F[(F.date >= a0) & (F.date <= a1)].sort_values("date")
        if not len(W_):
            continue
        agg = W_.groupby("aid").agg(games=("gameId", "nunique"), total=("p_fp", "sum"), var=("sd", lambda x: float((x ** 2).sum())),
                                     p_play=("p_play", "min"), mins=("p_min", "mean"))
        agg["p10"] = (agg.total - 1.2816 * np.sqrt(agg["var"])).clip(lower=0)
        agg["p90"] = agg.total + 1.2816 * np.sqrt(agg["var"])
        agg["exp"] = agg.total * agg.p_play          # rank by expected points, availability included
        agg = agg.sort_values("exp", ascending=False).head(400)
        games = W_.groupby("aid").apply(lambda g: [[x.date.strftime("%a"), ("vs " if x.home else ("n " if x.neutral else "at ")) + str(x.opp), r1(x.p_fp)] for x in g.itertuples()])
        rows = []
        for i, (aid, r) in enumerate(agg.iterrows(), 1):
            if aid not in last.index:
                continue
            lr = last.loc[aid]
            rows.append([i, lr["name"], lr["team"], pos(lr["pos"]), int(r.games), r1(r.total), r1(r.p10), r1(r.p90),
                         round(float(r.p_play), 2), r1(r.mins), int(aid), games.get(aid, []), r1(r.exp)])
        weeks.append(dict(label=label, start=a0.strftime("%Y-%m-%d"), end=a1.strftime("%Y-%m-%d"),
                          cols="rank name team pos games total p10 p90 p_play min aid games_list expected".split(), rows=rows))
jdump("week.json", dict(updated=NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), as_of=day, scoring_label=C.SC_LABEL, model=MODEL,
                        note="Totals add each game's projection, given the player plays; ranks use expected points, which weigh in his chance to play. Ranges treat games as independent.", weeks=weeks))

# ---------- daily history of board value, for player trend charts (current scoring only)
hist = jload("history.json", None)
if not hist or hist.get("scoring_label") != C.SC_LABEL:
    hist = dict(scoring_label=C.SC_LABEL, p={})
for row in board:
    seq = [e for e in hist["p"].get(str(row[16]), []) if e[0] != day]
    seq.append([day, row[4], row[0]])
    hist["p"][str(row[16])] = seq[-120:]
jdump("history.json", hist)
# ---------- game logs for board players (player pages), in current scoring, with any sealed projection for that game
try:
    ids = {int(r[16]) for r in board} | {int(p["aid"]) for p in slate} | {int(r[10]) for w in weeks for r in w["rows"]} | {int(a) for a in jload("players/index.json", {})} | {int(a) for a in jload("roster.json", {}).get("players", {})}
    gl = L[L.aid.isin(ids) & (L["min"] > 0)].copy()
    gs = G.drop_duplicates("id").set_index("id")
    sealed = {}
    for fn in sorted(os.listdir(os.path.join(OUT, "slates"))):
        sj = json.load(open(os.path.join(OUT, "slates", fn)))
        if sj.get("scoring") != C.SC_LABEL:
            continue                                      # only projections made in the current scoring
        for pl in sj.get("players", []):
            sealed[(int(pl["gameId"]), int(pl["aid"]))] = (pl.get("proj"), pl.get("p10"), pl.get("p90"))
    def side(r):
        g = gs.loc[r.gameId] if r.gameId in gs.index else None
        if g is None:
            return "", ""
        home = int(g.homeTeamId) == int(r.teamId)
        opp = g.awayTeam if home else g.homeTeam
        tag = "n " if bool(g.get("neutralSite", False)) else ("vs " if home else "at ")
        res = ""
        if "homePoints" in gs.columns and pd.notna(g.get("homePoints")) and pd.notna(g.get("awayPoints")):
            us, them = (g.homePoints, g.awayPoints) if home else (g.awayPoints, g.homePoints)
            res = ("W " if us > them else "L ") + f"{int(us)}-{int(them)}"
        return tag + str(opp), res
    logs = {}
    for r in gl.sort_values("date").itertuples():
        opp, res = side(r)
        pj = sealed.get((int(r.gameId), int(r.aid)), (None, None, None))
        logs.setdefault(str(int(r.aid)), []).append([pd.Timestamp(r.date).strftime("%Y-%m-%d"), opp, res, r1(r.min),
            int(r.pts), int(r.reb), int(r.ast), int(r.stl), int(r.blk), int(r.to), int(r.fgm), int(r.fga),
            int(r.fg3m), int(r.ftm), int(r.fta), r1(r.fp3), pj[0], pj[1], pj[2]])
    os.makedirs(os.path.join(OUT, "players"), exist_ok=True)
    cols = "date opp result min pts reb ast stl blk to fgm fga fg3m ftm fta fp proj p10 p90".split()
    for a, lg in logs.items():
        jdump(f"players/{a}.json", dict(updated=NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), scoring_label=C.SC_LABEL, cols=cols, log=lg))
    old = os.path.join(OUT, "gamelogs.json")
    if os.path.exists(old):
        os.remove(old)
except Exception as ex:          # game logs must never block the board
    print("game logs skipped:", ex)
# ---------- daily share graphics from today's sealed slate
try:
    import share
    if key in seals:
        share.make(os.path.join(OUT, "slates", key + ".json"), os.path.join(OUT, "share"))
except Exception as ex:          # a graphics failure must never block the board
    print("share graphics skipped:", ex)
print(f"{day}: board {len(board)}, slate {len(slate)} ({key + ' sealed' if key in seals else 'none'}), graded {sum(1 for g in grades.values() if g.get('status') == 'graded')}")
