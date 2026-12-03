"""
Shared projection code for the public college basketball board.

Runs the cbb-fantasy model (comceleney/fantasy-models) as-is for minutes, points, true shooting attempts,
rebounds, assists, steals, blocks and turnovers, then splits shooting into FGM, FGA, 3PM, FTM and FTA from
each player's own season shooting profile, shrunk toward position averages. Fantasy points use the site's
scoring (SC below).
"""
import json, os, sys
import numpy as np
import pandas as pd

SC = dict(pts=1.0, fg3m=1.0, fgm=2.0, fga=-1.0, ftm=1.0, fta=-1.0, reb=1.0, ast=2.0, stl=4.0, blk=4.0, to=-2.0)
STATS = list(SC)                  # order used in every exported stat array
SC_LABEL = "PTS 1, 3PM 1, FGM 2, FGA -1, FTM 1, FTA -1, REB 1, AST 2, STL 4, BLK 4, TO -2"
NON_D1_MULT = 1.17                # cbb-fantasy's multiplier for games against non-D-I opponents
# shrinkage strength in attempts toward the position prior
K = dict(ft_rate=40.0, ftp=40.0, p3=60.0, p3p=100.0)


def setup(model_dir):
    sys.path.insert(0, os.path.abspath(model_dir))
    import data as D, model as M
    return D, M


def shooting(cbb):
    """Per player-game shooting splits from the raw box scores."""
    p = pd.read_csv(os.path.join(cbb, "player_games.csv"), usecols=["gameId", "players"])
    rows = []
    for g in p.itertuples():
        for pl in json.loads(g.players):
            fg, f3, ft = pl.get("fieldGoals") or {}, pl.get("threePointFieldGoals") or {}, pl.get("freeThrows") or {}
            rows.append((g.gameId, pl["athleteId"], fg.get("made") or 0, fg.get("attempted") or 0,
                         f3.get("made") or 0, f3.get("attempted") or 0, ft.get("made") or 0, ft.get("attempted") or 0))
    S = pd.DataFrame(rows, columns="gameId aid fgm fga_x fg3m fg3a ftm fta_x".split())
    return S.drop_duplicates(["gameId", "aid"])


def load(cbb, D):
    L = D.add_margin(D.player_games(os.path.join(cbb, "player_games.csv")))
    L = L.merge(shooting(cbb), on=["gameId", "aid"], how="left")
    for c in ["fgm", "fg3m", "fg3a", "ftm"]:
        L[c] = L[c].fillna(0)
    L["fp3"] = fp_actual(L)
    T = D.team_games(os.path.join(cbb, "team_games.csv"))
    G = D.schedule(os.path.join(cbb, "games.csv"))
    return L, T, G


def fp_actual(L):
    return (SC["pts"] * L.pts + SC["fg3m"] * L.fg3m + SC["fgm"] * L.fgm + SC["fga"] * L.fga + SC["ftm"] * L.ftm
            + SC["fta"] * L.fta + SC["reb"] * L.reb + SC["ast"] * L.ast + SC["stl"] * L.stl + SC["blk"] * L.blk + SC["to"] * L.to)


def shoot_rates(H):
    """Shrunk shooting-profile rates per player from games before the projection date."""
    grp = H.assign(g=H.pos.fillna("").str[:1].replace({"P": "G", "S": "G"}).where(H.pos.notna(), "U"))
    tot = grp.groupby("aid").agg(fga=("fga", "sum"), fta=("fta", "sum"), ftm=("ftm", "sum"), fg3a=("fg3a", "sum"),
                                 fg3m=("fg3m", "sum"), g=("g", "last"))
    pri = grp.groupby("g").agg(fga=("fga", "sum"), fta=("fta", "sum"), ftm=("ftm", "sum"), fg3a=("fg3a", "sum"), fg3m=("fg3m", "sum"))
    lg = grp[["fga", "fta", "ftm", "fg3a", "fg3m"]].sum()
    pr = pri.reindex(tot.g).fillna(lg).set_axis(tot.index)
    out = pd.DataFrame(index=tot.index)
    out["ft_rate"] = (tot.fta + K["ft_rate"] * pr.fta / pr.fga) / (tot.fga + K["ft_rate"])
    out["ftp"] = (tot.ftm + K["ftp"] * pr.ftm / pr.fta) / (tot.fta + K["ftp"])
    out["p3"] = (tot.fg3a + K["p3"] * pr.fg3a / pr.fga) / (tot.fga + K["p3"])
    out["p3p"] = (tot.fg3m + K["p3p"] * lg.fg3m / lg.fg3a) / (tot.fg3a + K["p3p"])
    return out, dict(ft_rate=lg.fta / lg.fga, ftp=lg.ftm / lg.fta, p3=lg.fg3a / lg.fga, p3p=lg.fg3m / lg.fg3a)


def fit(L, T, day, M):
    """Everything the model needs, fit only on games before `day`."""
    Lb = L[L.date < day]
    H = Lb[Lb["min"] > 0]
    P = M.DEFAULTS
    R = M.fit_ratings(M.offdef_table(T), P, day)
    st = M.player_state(H, R, P)
    av = M.avail_features(H)
    av["p_play"] = M.predict_avail(av, M.fit_avail(H))
    rates, lg = shoot_rates(H)
    season = H.groupby("aid").agg(gp=("gameId", "nunique"), fpg=("fp3", "mean"), mpg=("min", "mean"))
    return dict(H=H, P=P, R=R, st=st, av=av, rates=rates, lg=lg, season=season, d1=set(T.teamId))


def project(ctx, pg, M):
    """pg: rows with aid, teamId, oppId, home, neutral, gameId, p_play. Returns pg with every stat and p_fp."""
    P, st, R = ctx["P"], ctx["st"], ctx["R"]
    e = M.project_games(st, pg[["aid", "teamId", "oppId", "home", "neutral"]], R, P)
    tot = (pg.p_play * e.p_min).groupby([pg.gameId, pg.teamId]).transform("sum")
    scale = (P["team_minutes"] / tot) ** P["minutes_norm"]
    for c in e.columns:
        e[c] = e[c] * scale.values
    nd = ~pg.oppId.isin(ctx["d1"])
    for c in [c for c in e.columns if c != "p_min"]:
        e.loc[nd, c] = e.loc[nd, c] * NON_D1_MULT
    out = pd.concat([pg.reset_index(drop=True), e.reset_index(drop=True)], axis=1)
    return expand(out, ctx)


def expand(out, ctx):
    rt = ctx["rates"].reindex(out.aid)
    lg = ctx["lg"]
    a = rt.ft_rate.fillna(lg["ft_rate"]).values
    out["p_fga"] = out.p_tsa / (1 + 0.44 * a)
    out["p_fta"] = a * out.p_fga
    out["p_ftm"] = rt.ftp.fillna(lg["ftp"]).values * out.p_fta
    out["p_fg3m"] = rt.p3.fillna(lg["p3"]).values * rt.p3p.fillna(lg["p3p"]).values * out.p_fga
    out["p_fgm"] = ((out.p_pts - out.p_ftm - out.p_fg3m) / 2).clip(lower=0)
    out["p_fgm"] = np.minimum(out.p_fgm, out.p_fga)
    out["p_fp"] = sum(SC[s] * out["p_" + s] for s in STATS)
    return out


def games_on(G, day, d1, only_unstarted_after=None):
    g = G[G.date == day]
    if only_unstarted_after is not None:
        g = g[(g.status == "scheduled") & (pd.to_datetime(g.startDate, utc=True) > only_unstarted_after)]
    side = pd.concat([
        pd.DataFrame(dict(gameId=g.id, teamId=g.homeTeamId, oppId=g.awayTeamId, opp=g.awayTeam,
                          home=~g.neutralSite.astype(bool), neutral=g.neutralSite.astype(bool), tip=g.startDate)),
        pd.DataFrame(dict(gameId=g.id, teamId=g.awayTeamId, oppId=g.homeTeamId, opp=g.homeTeam,
                          home=False, neutral=g.neutralSite.astype(bool), tip=g.startDate))])
    return side[side.teamId.isin(d1)]


def candidates(ctx, side):
    pg = side.merge(ctx["av"][["teamId", "aid", "p_play"]], on="teamId")
    return pg[pg.aid.isin(ctx["st"].index)].reset_index(drop=True)
