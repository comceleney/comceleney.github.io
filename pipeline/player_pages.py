"""
Player pages for comceleney.github.io.

python3 -I pipeline/player_pages.py <site root>

Reads data/cbb/board.json and data/cbb/players/index.json and writes:
  basketball/players/<slug>/index.html   one page per player who has ever been on the board
  basketball/players/index.html          the list of player pages
  sitemap-players.xml                    every player page, for search engines

Pages are filled from pipeline/player_template.html and pipeline/players_index_template.html,
which the site generator writes. A player's page stays up after he drops off the board.
"""
import html, json, os, re, sys, unicodedata

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://comceleney.github.io"
POS = {"G": "Guard", "F": "Forward", "C": "Center"}
P = lambda *a: os.path.join(ROOT, *a)


def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "player"


board = json.load(open(P("data/cbb/board.json")))
idx_path = P("data/cbb/players/index.json")
idx = json.load(open(idx_path)) if os.path.exists(idx_path) else {}

# add or refresh everyone on today's board; keep players who have dropped off
for r in board["rows"]:
    aid = str(r[16])
    e = idx.get(aid, {})
    e.update(name=r[1], team=r[2], pos=r[3], rank=r[0], value=r[4], on_board=True)
    idx[aid] = e
# also everyone projected on today's slate, so every name on the daily board has a page
sk = board.get("slate_key")
sp = P("data/cbb/slates", f"{sk}.json") if sk else None
if sp and os.path.exists(sp):
    for p in json.load(open(sp)).get("players", []):
        e = idx.setdefault(str(p["aid"]), {})
        e.update(name=p["name"], team=p["team"], pos=p.get("pos", ""))
wp = P("data/cbb/week.json")
if os.path.exists(wp):
    for w in json.load(open(wp)).get("weeks", []):
        for r in w.get("rows", []):
            e = idx.setdefault(str(r[10]), {})
            e.setdefault("name", r[1]); e.setdefault("team", r[2]); e.setdefault("pos", r[3])
# and every player on a D-I roster, so search can find anyone
rp = P("data/cbb/roster.json")
if os.path.exists(rp):
    for aid, b in json.load(open(rp)).get("players", {}).items():
        if not b.get("name"):
            continue
        e = idx.setdefault(str(aid), {})
        e.setdefault("name", b["name"]); e.setdefault("team", b.get("team") or ""); e.setdefault("pos", b.get("pos") or "")
on = {str(r[16]) for r in board["rows"]}
for aid, e in idx.items():
    if aid not in on:
        e["on_board"] = False
        e["rank"] = None
        e.pop("value", None)

# stable, unique slugs: a player keeps the slug he was first given
taken = {e["slug"]: aid for aid, e in idx.items() if e.get("slug")}
for aid, e in sorted(idx.items(), key=lambda kv: (kv[1].get("rank") or 9999, kv[0])):
    if e.get("slug"):
        continue
    s = slugify(e["name"])
    if s in taken:
        s = f"{s}-{slugify(e['team'])}"
    if s in taken:
        s = f"{s}-{aid}"
    e["slug"] = s
    taken[s] = aid

os.makedirs(os.path.dirname(idx_path), exist_ok=True)
json.dump(idx, open(idx_path, "w"), separators=(",", ":"), sort_keys=True)

tpl = open(P("pipeline/player_template.html")).read()
for aid, e in idx.items():
    out = tpl
    for k, v in (("__AID__", aid), ("__SLUG__", e["slug"]), ("__NAME__", html.escape(e["name"])),
                 ("__TEAM__", html.escape(e["team"])), ("__POS__", POS.get(e["pos"], e["pos"] or "Player"))):
        out = out.replace(k, v)
    d = P("basketball/players", e["slug"])
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "index.html"), "w") as f:
        f.write(out)

order = sorted(idx.values(), key=lambda e: (e.get("rank") or 9999, e["name"]))
json.dump(dict(p=[[e["slug"], e["name"], e["team"], e.get("pos") or "", e.get("rank")] for e in order]),
          open(P("data/cbb/players/search.json"), "w"), separators=(",", ":"))
items = "".join(
    f'<li><a href="/basketball/players/{e["slug"]}/"><b>{html.escape(e["name"])}</b>'
    f'<span>{html.escape(e["team"])}, {POS.get(e["pos"], e["pos"])}</span>'
    f'<em>{("No. " + str(e["rank"])) if e.get("rank") else "Off the board"}</em></a></li>' for e in order if e.get("rank"))
with open(P("basketball/players/index.html"), "w") as f:
    f.write(open(P("pipeline/players_index_template.html")).read().replace("__LIST__", items).replace("__COUNT__", f"{len(idx):,}"))

with open(P("sitemap-players.xml"), "w") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"<url><loc>{BASE}/basketball/players/{e['slug']}/</loc><changefreq>daily</changefreq></url>\n" for e in order)
            + "</urlset>\n")
print(f"player pages: {len(idx)} ({len(on)} on the board)")
