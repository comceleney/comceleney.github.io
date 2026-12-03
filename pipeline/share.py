"""Draws the daily share graphics (today's top 5) from the sealed slate. Inter font, SIL OFL 1.1."""
import datetime as dt, json, os
from zoneinfo import ZoneInfo
CT = ZoneInfo("America/Chicago")
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
F = lambda w, s: ImageFont.truetype(os.path.join(HERE, "fonts", f"Inter-{w}.otf"), s)
BLUE, DEEP, INK, WHITE, PALE, ACC, BAR = "#1d3fcf", "#1734ad", "#0f1420", "#ffffff", "#cdd8ff", "#ff5a36", "#8fa4ff"


def _ct(iso):
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(CT)
    return t.strftime("%-I:%M %p").replace("AM", "a.m.").replace("PM", "p.m.")


def _tip(iso):
    t = dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(CT)
    return t.strftime("%-I:%M").lstrip("0") + (" p.m." if t.hour >= 12 else " a.m.")


def _fit(d, text, font_w, size, maxw):
    while size > 12 and d.textlength(text, font=F(font_w, size)) > maxw:
        size -= 1
    return F(font_w, size)


def draw(slate, out_dir, W, H, name, teams=None):
    teams = teams or {}
    rows = sorted(slate["players"], key=lambda r: -r["proj"])[:5]
    day = dt.date.fromisoformat(slate["date"])
    im = Image.new("RGB", (W, H), BLUE)
    d = ImageDraw.Draw(im)
    pad = int(W * 0.06)
    sq = H > W * 0.8
    # header band
    hb = int(H * (0.2 if sq else 0.22))
    d.rectangle([0, 0, W, hb], fill=DEEP)
    d.text((pad, int(hb * 0.2)), "College basketball", font=F("SemiBold", int(H * (0.03 if sq else 0.04))), fill=PALE)
    d.text((pad, int(hb * 0.42)), f"Today's top 5, {day.strftime('%a., %b.')} {day.day}", font=F("ExtraBold", int(H * (0.052 if sq else 0.068))), fill=WHITE)
    # rows
    top, bottom = hb + int(H * 0.04), H - int(H * (0.12 if sq else 0.14))
    rh = (bottom - top) / 5
    mx = max(r["p90"] for r in rows)
    barw = int(W * (0.26 if not sq else 0.24))
    nfont = F("ExtraBold", int(rh * (0.32 if sq else 0.42)))
    numx = W - pad - barw - int(W * 0.02)
    for i, r in enumerate(rows):
        y = top + i * rh
        if i:
            d.line([pad, y, W - pad, y], fill="#3a57d8", width=2)
        cy = y + rh / 2
        d.text((pad, cy), str(i + 1), font=F("ExtraBold", int(rh * 0.42)), fill=PALE, anchor="lm")
        nx = pad + int(W * 0.06)
        name_w = numx - nx - d.textlength("00.0", font=nfont) - int(W * 0.04)
        d.text((nx, cy - rh * 0.14), r["name"], font=_fit(d, r["name"], "Bold", int(rh * 0.3), name_w), fill=WHITE, anchor="lm")
        sub = f"{r['team']} {r['opp']}, {_tip(r['tip'])}"
        sx = nx
        c = teams.get(r["team"])
        if c:
            cf = F("Bold", int(rh * 0.15))
            cw = max(d.textlength(c[0], font=cf) + rh * 0.12, rh * 0.42)
            ch = rh * 0.24
            d.rounded_rectangle([sx, cy + rh * 0.2 - ch / 2, sx + cw, cy + rh * 0.2 + ch / 2], radius=int(ch * 0.2), fill=c[1])
            d.text((sx + cw / 2, cy + rh * 0.2), c[0], font=cf, fill=c[2], anchor="mm")
            sx += cw + rh * 0.1
        d.text((sx, cy + rh * 0.2), sub, font=_fit(d, sub, "Regular", int(rh * 0.2), name_w - (sx - nx)), fill=PALE, anchor="lm")
        d.text((numx, cy), f"{r['proj']:.1f}", font=nfont, fill=WHITE, anchor="rm")
        bx, bh = numx + int(W * 0.02), max(8, int(rh * 0.14))
        d.rounded_rectangle([bx, cy - bh / 2, bx + barw, cy + bh / 2], radius=bh // 2, fill="#2f4fdc")
        x0, x1 = bx + barw * r["p10"] / mx, bx + barw * r["p90"] / mx
        d.rounded_rectangle([x0, cy - bh / 2, x1, cy + bh / 2], radius=bh // 2, fill=BAR)
        xp = bx + barw * r["proj"] / mx
        d.rectangle([xp - 2, cy - bh, xp + 2, cy + bh], fill=ACC)
    # footer
    fy = H - int(H * (0.12 if sq else 0.14)) + int(H * 0.025)
    d.text((pad, fy), "comceleney.github.io/basketball", font=F("Bold", int(H * (0.03 if sq else 0.036))), fill=WHITE)
    note = f"Projected fantasy points, 80% range. Points-league scoring. Sealed {_ct(slate['sealed_at'])} CT."
    d.text((pad, fy + int(H * (0.045 if sq else 0.055))), note, font=_fit(d, note, "Regular", int(H * (0.022 if sq else 0.027)), W - 2 * pad), fill=PALE)
    os.makedirs(out_dir, exist_ok=True)
    im.save(os.path.join(out_dir, name), optimize=True)
    return rows


def make(slate_path, out_dir):
    slate = json.load(open(slate_path))
    if not slate.get("players"):
        return None
    tp = os.path.join(os.path.dirname(os.path.abspath(out_dir)), "teams.json")
    teams = json.load(open(tp)).get("teams", {}) if os.path.exists(tp) else {}
    rows = draw(slate, out_dir, 1200, 675, "top5-wide.png", teams)
    draw(slate, out_dir, 1080, 1080, "top5-square.png", teams)
    day = dt.date.fromisoformat(slate["date"])
    lines = [f"{i + 1}. {r['name']}, {r['team']} {r['opp']}: {r['proj']:.1f}" for i, r in enumerate(rows)]
    caption = (f"Today's top 5 college fantasy basketball projections ({day.strftime('%b.')} {day.day}):\n\n" + "\n".join(lines)
               + "\n\nPoints-league scoring, sealed before tipoff and graded tomorrow. Full board and week planner: comceleney.github.io/basketball")
    meta = dict(date=slate["date"], sealed_at=slate["sealed_at"], caption=caption,
                files=dict(wide="top5-wide.png", square="top5-square.png"))
    json.dump(meta, open(os.path.join(out_dir, "share.json"), "w"), indent=1)
    return meta
