"""
Public college basketball board for comceleney.github.io.

Runs the cbb-fantasy model (from comceleney/fantasy-models) on a fresh CollegeBasketballData pull and writes:
  data/cbb/board.json      all-D-I talent board (per-game value vs an average opponent, neutral floor)
  data/cbb/slates/D.json   today's projections, sealed: written once per date, never overwritten
  data/cbb/seals.json      SHA-256 and UTC timestamp of each sealed slate
  data/cbb/grades.json     each past sealed slate graded against actual box scores

python3 -I cbb_public.py <model dir> <cbb_data dir> <site data/cbb dir>

Only games that have not started when the script runs are sealed. A slate file whose hash no longer
matches its seal is reported as broken and never graded.
"""
import datetime as dt, hashlib, json, os, sys
import numpy as np
import pandas as pd

MODEL_DIR, CBB, OUT = sys.argv[1:4]
sys.path.insert(0, os.path.abspath(MODEL_DIR))
import data as D
import model as M

NON_D1_FP_MULT = 1.17
QBINS = [0, 6, 10, 14, 18, 22, 26, 60]
SLATE_MIN_PPLAY, SLATE_MIN_MIN = 0.8, 15.0   # selection is fixed before tipoff
BOARD_N = 300
NOW = pd.Timestamp.now(tz="UTC")
TODAY = NOW.tz_convert("America/New_York").normalize().tz_localize(None)
os.makedirs(os.path.join(OUT, "slates"), exist_ok=True)


def jload(name, default):
    p = os.path.join(OUT, name)
    return json.load(open(p)) if os.path.exists(p) else default


def jdump(name, obj):
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(obj, f, separators=(",", ":"), sort_keys=True)


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


POS = {"G": "G", "PG": "G", "SG": "G", "F": "F", "SF": "F", "PF": "F", "C": "C"}


def pos(x):
    return POS.get(str(x).upper(), "") if isinstance(x, str) else ""


def r1(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 1)


L_all = D.add_margin(D.player_games(os.path.join(CBB, "player_games.csv")))
T = D.team_games(os.path.join(CBB, "team_games.csv"))
G = D.schedule(os.path.join(CBB, "games.csv"))
L = L_all[L_all.date < TODAY]
H = L[L["min"] > 0]
P = M.DEFAULTS
q = json.load(open(os.path.join(MODEL_DIR, "quantiles.json")))
Q = np.array([[q[str(i)]["10"], q[str(i)]["50"], q[str(i)]["90"]] for i in range(len(q))])

R = M.fit_ratings(M.offdef_table(T), P, TODAY)
st = M.player_state(H, R, P)
av = M.avail_features(H)
av["p_play"] = M.predict_avail(av, M.fit_avail(H))
d1 = set(T.teamId)
# public pages list D-I programs only: teams with a D-I conference in the schedule
D1PUB = set(pd.concat([G.loc[G.homeConference.notna(), "homeTeamId"], G.loc[G.awayConference.notna(), "awayTeamId"]]).astype(int))
last = H.sort_values("date").drop_duplicates("aid", keep="last").set_index("aid")
season = H.groupby("aid").agg(gp=("gameId", "nunique"), fpg=("fp", "mean"), mpg=("min", "mean"))

# ---------- today's games, projected exactly as run.py does
start = pd.to_datetime(G.startDate, utc=True)
sched = G[(G.date == TODAY) & (G.status == "scheduled") & (start > NOW)]
side = pd.concat([
    pd.DataFrame(dict(gameId=sched.id, teamId=sched.homeTeamId, oppId=sched.awayTeamId, opp=sched.awayTeam,
                      home=~sched.neutralSite.astype(bool), neutral=sched.neutralSite.astype(bool),
                      tip=sched.startDate)),
    pd.DataFrame(dict(gameId=sched.id, teamId=sched.awayTeamId, oppId=sched.homeTeamId, opp=sched.homeTeam,
                      home=False, neutral=sched.neutralSite.astype(bool), tip=sched.startDate))])
side = side[side.teamId.isin(d1)]
pg = side.merge(av[["teamId", "aid", "p_play"]], on="teamId")
pg = pg[pg.aid.isin(st.index)].reset_index(drop=True)
slate = []
if len(pg):
    e = M.project_games(st, pg[["aid", "teamId", "oppId", "home", "neutral"]], R, P)
    tot = (pg.p_play * e.p_min).groupby([pg.gameId, pg.teamId]).transform("sum")
    scale = (P["team_minutes"] / tot) ** P["minutes_norm"]
    for c in e.columns:
        e[c] = e[c] * scale.values
    nd = ~pg.oppId.isin(d1)
    for c in [c for c in e.columns if c != "p_min"]:
        e.loc[nd, c] = e.loc[nd, c] * NON_D1_FP_MULT
    pg = pd.concat([pg, e], axis=1)
    qi = np.clip(np.digitize(pg.p_fp, QBINS) - 1, 0, len(Q) - 1)
    pg["p10"] = np.maximum(pg.p_fp + Q[qi, 0], 0)
    pg["p90"] = pg.p_fp + Q[qi, 2]
    sel = pg[(pg.p_play >= SLATE_MIN_PPLAY) & (pg.p_min >= SLATE_MIN_MIN) & pg.teamId.isin(D1PUB)].sort_values("p_fp", ascending=False)
    for r in sel.itertuples():
        lr = last.loc[r.aid]
        slate.append(dict(aid=int(r.aid), name=lr["name"], team=lr["team"], pos=pos(lr["pos"]),
                          opp=("vs " if r.home else ("n " if r.neutral else "at ")) + str(r.opp), gameId=int(r.gameId),
                          tip=r.tip, p_play=round(float(r.p_play), 2), p_min=r1(r.p_min), proj=r1(r.p_fp),
                          p10=r1(r.p10), p90=r1(r.p90), base=r1(season.fpg.get(r.aid)), gp=int(season.gp.get(r.aid, 0)),
                          stats=[r1(getattr(r, 'p_' + k)) for k in ('pts', 'reb', 'ast', 'stl', 'blk', 'to')]))

# ---------- seal today's slate (write once)
seals = jload("seals.json", {})
day = TODAY.strftime("%Y-%m-%d")
spath = os.path.join(OUT, "slates", day + ".json")
if slate and day not in seals and not os.path.exists(spath):
    with open(spath, "w") as f:
        json.dump(dict(date=day, sealed_at=NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), model="cbb-fantasy v2",
                       scoring="PTS 1, REB 1.25, AST 1.5, STL 2, BLK 2, TO -1",
                       rule=f"p_play >= {SLATE_MIN_PPLAY} and projected minutes >= {SLATE_MIN_MIN}, games not yet started",
                       players=slate), f, separators=(",", ":"), sort_keys=True)
    seals[day] = dict(sha256=sha(spath), sealed_at=NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), n=len(slate))
jdump("seals.json", seals)

# ---------- grade every past sealed slate that has final box scores
grades = jload("grades.json", {})
played = L_all.set_index(["gameId", "aid"])
final_ids = set(G[G.status == "final"].id)
for d, s in sorted(seals.items()):
    if d >= day or d in grades:
        continue
    p = os.path.join(OUT, "slates", d + ".json")
    if not os.path.exists(p) or sha(p) != s["sha256"]:
        grades[d] = dict(status="broken seal"); continue
    rows = json.load(open(p))["players"]
    if not rows or any(r["gameId"] not in final_ids for r in rows):
        continue   # wait until every game on the slate is final
    g = []
    for r in rows:
        k = (r["gameId"], r["aid"])
        mins = float(played.loc[k, "min"]) if k in played.index else 0.0
        if mins > 0:
            g.append((r["proj"], r["p10"], r["p90"], r["base"], float(played.loc[k, "fp"])))
    if not g:
        continue
    a = np.array(g, dtype=float)
    err, berr = a[:, 0] - a[:, 4], a[:, 3] - a[:, 4]
    grades[d] = dict(status="graded", n=len(rows), played=len(g), dnp=len(rows) - len(g),
                     mae=round(float(np.abs(err).mean()), 2), base_mae=round(float(np.abs(berr).mean()), 2),
                     rmse=round(float(np.sqrt((err ** 2).mean())), 2), base_rmse=round(float(np.sqrt((berr ** 2).mean())), 2),
                     bias=round(float(err.mean()), 2),
                     cover=round(float(((a[:, 4] >= a[:, 1]) & (a[:, 4] <= a[:, 2])).mean()), 3))
jdump("grades.json", grades)

# ---------- talent board
neu = pd.DataFrame(dict(aid=st.index, teamId=st.teamId.values, oppId=-1, home=False, neutral=True))
en = M.project_games(st, neu, R, P)
b = pd.DataFrame(dict(aid=st.index, teamId=st.teamId.values, val=en.p_fp.values, mins=en.p_min.values, pts=en.p_pts.values, reb=en.p_reb.values,
                      ast=en.p_ast.values, stl=en.p_stl.values, blk=en.p_blk.values, to=en.p_to.values))
b = b.join(season, on="aid").join(last[["name", "team", "pos"]], on="aid")
b["p_play"] = b.aid.map(av.drop_duplicates("aid", keep="last").set_index("aid").p_play)
b = b[(b.gp >= 3) & (b.mpg >= 10) & b.teamId.isin(D1PUB)].sort_values("val", ascending=False).head(BOARD_N)
today_proj = {r["aid"]: r for r in slate}
# ---- movement since the last day's board: keep a snapshot of the most recent earlier day
bpath, ppath = os.path.join(OUT, "board.json"), os.path.join(OUT, "board_prev.json")
old = jload("board.json", None)
if old and old.get("as_of", day) < day and "aid" in old.get("cols", []):
    jdump("board_prev.json", old)
prev = jload("board_prev.json", None)
pidx = {}
if prev and prev.get("as_of", day) < day:
    c = prev["cols"]
    for row in prev["rows"]:
        r = dict(zip(c, row)); pidx[r["aid"]] = r
W8 = dict(pts=1.0, reb=1.25, ast=1.5, stl=2.0, blk=2.0, to=-1.0)
NAMES = dict(pts="points", reb="rebounds", ast="assists", stl="steals", blk="blocks", to="turnovers", min="minutes")


def why(cur, old):
    if old is None:
        return None, None, "New to the top 300"
    dv = cur["value"] - old["value"]
    parts = sorted(((abs(W8[k] * (cur[k] - old[k])), k, cur[k] - old[k]) for k in W8), reverse=True)
    bits = []
    if abs(cur["min"] - old["min"]) >= 1.5:
        bits.append(f"minutes {'up' if cur['min'] > old['min'] else 'down'} {abs(cur['min'] - old['min']):.1f}")
    for size, k, d in parts[:2]:
        if size >= 0.4:
            bits.append(f"{NAMES[k]} {'+' if d > 0 else '-'}{abs(d):.1f}")
    return old["rank"], round(dv, 1), ("; ".join(bits) if bits else "small changes across the line")


board = []
for i, r in enumerate(b.itertuples(), 1):
    t = today_proj.get(int(r.aid))
    board.append([i, r.name, r.team, pos(r.pos), r1(r.val), r1(r.mins), r1(r.pts), r1(r.reb),
                  r1(r.ast), r1(r.stl), r1(r.blk), r1(r.to), r1(r.fpg), int(r.gp), round(float(r.p_play), 2),
                  (t["opp"] + " · " + str(t["proj"])) if t else "", int(r.aid)])
cols = "rank name team pos value min pts reb ast stl blk to season_fpg gp p_play today aid".split()
for row in board:
    cur = dict(zip(cols, row))
    pr, dv, w = why(cur, pidx.get(cur["aid"])) if pidx else (None, None, None)
    row += [pr, dv, w]
# ---- schedule strip (next 7 days, games per day by team) and data-quality checks
days7 = [TODAY + pd.Timedelta(days=i) for i in range(7)]
up = G[(G.date >= days7[0]) & (G.date <= days7[-1]) & (G.status.isin(["scheduled", "in_progress"]) | (G.date == TODAY))]
cnt = pd.concat([up[["date", "homeTeamId"]].rename(columns={"homeTeamId": "t"}), up[["date", "awayTeamId"]].rename(columns={"awayTeamId": "t"})])
cnt = cnt.groupby(["t", "date"]).size()
tid = dict(zip(b.aid, b.teamId))
for row in board:
    t = tid.get(row[16])
    row.append("".join(str(int(cnt.get((t, d), 0))) for d in days7))
yday = TODAY - pd.Timedelta(days=1)
fin_y = set(G[(G.date == yday) & (G.status == "final") & (G.homeTeamId.isin(D1PUB) | G.awayTeamId.isin(D1PUB))].id)
box_y = set(L_all[L_all.date == yday].gameId) & fin_y
warnings = []
if fin_y and len(box_y) < 0.9 * len(fin_y):
    warnings.append(f"Box scores are missing for {len(fin_y) - len(box_y)} of {len(fin_y)} games from {yday.strftime('%b. %-d')}. Some projections may not reflect the latest games.")
done = L_all[L_all["min"] > 0].date.max()
jdump("board.json", dict(updated=NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), as_of=day, games_in_data=int(H.gameId.nunique()),
                         data_through=done.strftime("%Y-%m-%d") if pd.notna(done) else None, warnings=warnings,
                         sources=["CollegeBasketballData.com box scores, schedules and team stats"],
                         sched_start=day, scoring=dict(pts=1, reb=1.25, ast=1.5, stl=2, blk=2, to=-1),
                         prev_as_of=prev["as_of"] if pidx else None, model="cbb-fantasy v2",
                         cols=cols + ["prev_rank", "d_value", "why", "sched7"], rows=board))
print(f"{day}: board {len(board)}, slate {len(slate)} ({'sealed' if day in seals else 'none'}), graded {sum(1 for g in grades.values() if g.get('status') == 'graded')}")
