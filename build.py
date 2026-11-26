#!/usr/bin/env python3
"""news-image-20261125 — v3 FACT-CLEANUP edition (built from v2.1).

Same 1024x1024 layout as v2.1 (masthead -> region ribbon -> 6-stat band
-> timeline -> heroes + map + index strip -> 10 minis -> ALSO -> DATE
CHECK -> legend + sources), same Pillow-only deterministic build. v3
changes ONLY facts per Fura's 26 Nov 16:19 WIB spec:
- Huawei REMOVED everywhere (hero 3, stat 3, sub-headline) -> DATE CHECK
  LEFT OUT; Shenzhou-24 promoted to hero 3 (docking 03:56 UTC — v2.1
  timeline said 04:56, conflict flagged in BUILD_REPORT.md).
- Ras Tanura/Riyadh corrected: hero 1 badge CLAIM, "4 drones destroyed,
  no injuries"; stats "4 DRONES DOWNED" (15pt shrink floor — see
  numbers_band) and "14 ECONOMIES".
- Cairo fact 25 -> 21 injured; Hormuz mini head drops the "4th" count
  (shortened to 2 lines at 14pt — see MINIS note); Kyiv overnight
  strikes become mini 4 (EUROPE); DATE CHECK LEFT OUT grows to 7 items
  (11pt body to fit 4 rows in the 72px box).
NO submit, NO commit, NO bundle, NO kit, NO keypair, NO network.

1024x1024 PNG broadsheet, Python + Pillow, deterministic (no network, no
clock, no randomness). Every drawn text line is tracked as a box; overflow,
truncation and overlap fail the build (exit 1).

V2 preserves the v1 editorial layout exactly (masthead -> region ribbon ->
6-stat data band -> full-day UTC timeline -> left 2 stacked heroes, right
world pin map + region index strip + 3rd hero beneath -> 10 numbered minis
(2x5) -> ALSO ticker (3 cols, 17 items) -> DATE CHECK box -> legend +
sources) and only changes content + polish: full-day 25 Nov stories
(3 heroes + 10 minis + 17 ALSO = 30), fonts +15-20% in minis/ALSO/date
check, region colour-coding, vector hero illustrations, tidier map pins.

Content: Fura's v2 brief (25 Nov 2026 full day) + v1 RESEARCH.md refresh
section for the retained v1 items. No story or number invented. Sources
not given by Fura are labelled "Wires". TAKA SIGN: U+09F3 (taka) is in
NEITHER Liberation nor DejaVu (verified by cmap check) — it would render
as a tofu box, so "TK 17,000" is used everywhere instead (stat, mini
head/fact). Euro (U+20AC) IS in both fonts and renders fine.
"""
import hashlib
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

W = H = 1024
PAPER = (250, 247, 240)   # #FAF7F0 cream
INK = (26, 26, 26)        # #1A1A1A charcoal
RED = (163, 22, 33)
WHITE = (255, 255, 255)
GREY = (110, 105, 92)
CARD = (255, 255, 255)
EDGE = (200, 192, 172)
MAP_BG = (238, 233, 220)
MAP_FILL = (201, 194, 178)

BADGE_FILL = {"CONFIRMED": (30, 107, 58), "CLAIM": (180, 83, 9),
              "REPORTED": (47, 75, 124)}
REGION_FILL = {
    # Fura's 9 region colours (exact hex) — used for the ribbon, hero top
    # bars, mini left bars + kick labels, ALSO number pills, map index.
    "EUROPE": (21, 101, 192), "MIDDLE EAST": (198, 40, 40),
    "AFRICA": (46, 125, 50), "EAST ASIA": (106, 27, 154),
    "SOUTH ASIA": (239, 108, 0), "N. AMERICA": (2, 119, 189),
    "LATIN AMERICA": (249, 168, 37), "OCEANIA": (0, 131, 143),
    "WORLD & SPACE": (69, 90, 100),
}
# Regions whose pill text must be dark (white is unreadable on the yellow).
DARK_TEXT_REGIONS = {"LATIN AMERICA"}
RIBBON_REGIONS = ["EUROPE", "MIDDLE EAST", "AFRICA", "EAST ASIA",
                  "SOUTH ASIA", "N. AMERICA", "LATIN AMERICA", "OCEANIA",
                  "WORLD & SPACE"]

FONT_DIRS = ["/usr/share/fonts/truetype/liberation",
             "/usr/share/fonts/truetype/dejavu"]


def load_font(bold, size, serif=False, italic=False):
    if serif:
        if bold and italic:
            names = ["LiberationSerif-BoldItalic.ttf", "DejaVuSerif-Bold.ttf"]
        elif bold:
            names = ["LiberationSerif-Bold.ttf", "DejaVuSerif-Bold.ttf"]
        elif italic:
            names = ["LiberationSerif-Italic.ttf", "DejaVuSerif.ttf"]
        else:
            names = ["LiberationSerif-Regular.ttf", "DejaVuSerif.ttf"]
    else:
        if bold and italic:
            names = ["LiberationSans-BoldItalic.ttf", "DejaVuSans-Bold.ttf"]
        elif bold:
            names = ["LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"]
        elif italic:
            names = ["LiberationSans-Italic.ttf", "DejaVuSans.ttf"]
        else:
            names = ["LiberationSans-Regular.ttf", "DejaVuSans.ttf"]
    for d in FONT_DIRS:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return ImageFont.truetype(p, int(size))
    return ImageFont.load_default()


def wrap_text(draw, text, fnt, max_w):
    out, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=fnt) <= max_w:
            cur = trial
        else:
            if cur:
                out.append(cur)
            cur = word
    if cur:
        out.append(cur)
    return out


class Audit:
    """Tracks every text box; records overflow / truncation / overlap."""

    def __init__(self):
        self.boxes = []   # (label, x0, y0, x1, y1)
        self.problems = []

    def put(self, draw, xy, lines, fnt, fill, cap=None, label="text"):
        x, y = xy
        step = int(fnt.size * 1.22)
        for ln in lines:
            w = draw.textlength(ln, font=fnt)
            self.boxes.append((label, x, y, x + w, y + fnt.size))
            if cap is not None and w > cap + 0.5:
                self.problems.append(
                    f"OVERFLOW {label}: '{ln}' {w:.0f}px > {cap}px")
            draw.text((x, y), ln, font=fnt, fill=fill)
            y += step
        return y

    def check_overlaps(self):
        n = 0
        for i in range(len(self.boxes)):
            for j in range(i + 1, len(self.boxes)):
                a, b = self.boxes[i], self.boxes[j]
                if a[0].startswith("deco") or b[0].startswith("deco"):
                    continue
                if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                    n += 1
                    self.problems.append(f"OVERLAP {a[0]} vs {b[0]}")
        return n


# ---------------------------------------------------------------- data
# Heroes 1-3 (Fura v2 spec). Heads <= ~52 chars (2 lines at 19pt in
# 356px — heads MUST stay 2 lines: a 3rd line collides with the fact);
# facts <= ~100 chars (2 lines at 12.5pt full width). "illustration":
# vector panel drawn on the left of the card (see hero_illustration).
HEROES = [
    {"tag": "MIDDLE EAST · SECURITY", "badge": "CLAIM",
     "region": "MIDDLE EAST", "src": "SPA · Reuters · Al Jazeera",
     "head": "Houthis claim drone strike on Ras Tanura refinery & Riyadh",
     "fact": "Coalition says 4 drones destroyed with no injuries "
             "reported; Brent oil jumps +3.7% to $94.61.",
     "illustration": "refinery"},
    {"tag": "AFRICA · DISASTER", "badge": "CONFIRMED",
     "region": "AFRICA", "src": "Egypt Interior Min. · Reuters · AFP",
     "head": "Fuel tanker overturns & explodes on Cairo Ring Road",
     "fact": "31 killed, 21 injured in the blast and fire. Ring Road "
             "closed as crews clear the wreckage.",
     "illustration": "blast"},
    {"tag": "CHINA · SPACE", "badge": "CONFIRMED",
     "region": "EAST ASIA", "src": "Wires",
     "head": "Shenzhou-24 docks at Tiangong; 1st Pakistani in space",
     "fact": "Docks 03:56 UTC; Muhammad Zeeshan Ali becomes 1st "
             "Pakistani in space.",
     "illustration": "rocket"},
]

# Minis 4-13. Heads MUST be <=2 lines at 14pt in 174px (~42 chars —
# a 3rd line collides with the fact at the new font size); facts <=2
# lines at 12pt in 174px (~48 chars). Sources: "Wires" where Fura gave
# no outlet (never invented). Taka sign replaced by "TK" (see header).
MINIS = [
    {"num": 4, "kick": "UKRAINE", "badge": "CONFIRMED",
     "region": "EUROPE", "icon": "missile", "src": "Wires",
     "head": "Kyiv hit by overnight missile strikes",
     "fact": "Power cut in 5 regions; mall struck, 3 wounded."},
    {"num": 5, "kick": "GAZA", "badge": "REPORTED",
     "region": "MIDDLE EAST", "icon": "flame", "src": "Wires",
     "head": "Gaza strike kills Hamas security chief",
     "fact": "Al-Shati camp: official, wife, 2 daughters; 7 more dead."},
    {"num": 6, "kick": "BANGLADESH", "badge": "REPORTED",
     "region": "SOUTH ASIA", "icon": "bars", "src": "Wires",
     "head": "Bangladesh raises wage to TK 17,000",
     "fact": "Unions reject it; factories close, 108 BGB platoons out."},
    {"num": 7, "kick": "USA", "badge": "CONFIRMED",
     "region": "N. AMERICA", "icon": "blast", "src": "Wires",
     "head": "US Army detonates ~5 tons of lead azide",
     "fact": "Iowa blast; disaster declared over lead dust fears."},
    {"num": 8, "kick": "OCEANIA", "badge": "CONFIRMED",
     "region": "OCEANIA", "icon": "scale", "src": "Reuters · AP",
     "head": "Australia & Solomons sign security treaty",
     "fact": "Canberra is primary partner; China pact ends."},
    # V3: Fura's head "IRGC claims LNG carrier & tanker hit mines in
    # Hormuz" (53 chars) wraps to 3 lines at 14pt in 174px, so the head
    # below drops only "in Hormuz" — the kick HORMUZ + region keep the
    # location, and every other fact word (IRGC, claims, LNG carrier,
    # tanker, mines) is kept verbatim. The "4th" count is gone.
    {"num": 9, "kick": "HORMUZ", "badge": "CLAIM",
     "region": "MIDDLE EAST", "icon": "ship", "src": "Wires · CENTCOM",
     "head": "IRGC claims LNG carrier & tanker hit mines",
     "fact": "CENTCOM denies it: routes cleared, mine-free."},
    {"num": 10, "kick": "USA", "badge": "CONFIRMED",
     "region": "N. AMERICA", "icon": "pct", "src": "Reuters",
     "head": "US proposes tariffs on 14 trade partners",
     "fact": "China 20% highest; EU capped at 15%. Comment period."},
    {"num": 11, "kick": "GREECE", "badge": "REPORTED",
     "region": "EUROPE", "icon": "chart", "src": "Wires",
     "head": "Greece general strike halts Athens",
     "fact": "~15,000 march in Athens; transport at a standstill."},
    {"num": 12, "kick": "UKRAINE", "badge": "CONFIRMED",
     "region": "EUROPE", "icon": "missile", "src": "ISW",
     "head": "Putin vows retaliation for refinery strikes",
     "fact": "Says Kyiv ignored Trump's request to stop hits."},
    {"num": 13, "kick": "IRAQ", "badge": "REPORTED",
     "region": "MIDDLE EAST", "icon": "drop", "src": "Wires",
     "head": "Iraq court rules on Kurdish oil exports",
     "fact": "Federal court decision on Kurdish oil revenues."},
]

# ALSO 14-30. One line each (<= ~52 chars, 12pt in 318px). Third field
# is the region (drives the number-pill colour). Sources: "Wires" where
# Fura gave no outlet. Dropped vs v1 (space / pre-25 Nov — see report):
# Brazil storm toll, Ethiopia displacement, S. Africa jobless, Nepal
# visit, Japan-India drills, BJP-Akali reunion, England T20I win,
# Gaza UNRWA-worker strike (superseded by Al-Shati mini #5).
ALSO = [
    (14, "EU & UK fine fragrance cartel €570M (Wires)", "EUROPE"),
    (15, "ISIS attacks Hasakah, Syria (Wires)", "MIDDLE EAST"),
    (16, "NATO jet cleared over Poland (Fox · Reuters)", "EUROPE"),
    (17, "Kyiv: Benghazi ship strike self-defence (Reuters)", "AFRICA"),
    (18, "India 3rd most powerful in Asia — Lowy (Wires)", "SOUTH ASIA"),
    (19, "WHO evacuates Ebola staff in DRC (WHO)", "AFRICA"),
    (20, "700,000 Russian soldiers killed, incl. missing", "EUROPE"),
    (21, "Gaza death toll 74,746 — REPORTED (WAFA)", "MIDDLE EAST"),
    (22, "Zhytomyr grid hit in overnight strikes (Wires)", "EUROPE"),
    (23, "Odesa power out up to 3 weeks; pylons down (Wires)", "EUROPE"),
    (24, "EU proposes 22nd Russia sanctions package (Wires)", "EUROPE"),
    (25, "Kyiv asks NATO for 40 jets; German UAV deal (Wires)", "EUROPE"),
    (26, "Denmark backs 'ghetto law' evictions (Reuters)", "EUROPE"),
    (27, "Spain drops all charges vs Puigdemont (Wires)", "EUROPE"),
    (28, "Estonia to shut Russia crossings from 1 Dec (Wires)", "EUROPE"),
    (29, "Colombia frees supermarket siege hostages (Wires)",
     "LATIN AMERICA"),
    (30, "266m face acute food insecurity — WFP (Wires)", "WORLD & SPACE"),
]

# THE DAY IN NUMBERS — Fura v2 spec, exactly. "TK 17,000": taka sign
# U+09F3 is absent from Liberation/DejaVu (tofu) — TK used instead.
NUMBERS = [
    ("31 DEAD", ["Cairo Ring Road", "tanker blast"]),
    ("4 DRONES DOWNED", ["Intercepted near", "Ras Tanura"]),
    ("14 ECONOMIES", ["Targeted by new", "US tariffs"]),
    ("1ST PAKISTANI", ["Astronaut on", "Shenzhou-24"]),
    ("TK 17,000", ["Bangladesh garment", "wage hike"]),
    (">€570M", ["EU & UK fragrance", "cartel fine"]),
]

# Simplified continent outlines (lon, lat) — schematic flat-vector map.
LAND = {
    "NA": [(-168, 66), (-140, 70), (-120, 72), (-100, 73), (-85, 70),
           (-70, 60), (-55, 47), (-65, 44), (-75, 35), (-85, 28),
           (-97, 16), (-105, 20), (-115, 28), (-125, 40), (-145, 60),
           (-160, 58)],
    "SA": [(-80, 10), (-72, 4), (-58, -2), (-45, -8), (-40, -20),
           (-48, -28), (-58, -35), (-66, -48), (-72, -52), (-75, -35),
           (-75, -18), (-80, -5)],
    "AF": [(-17, 15), (-10, 30), (0, 35), (10, 37), (22, 33), (32, 31),
           (38, 22), (43, 12), (51, 11), (48, 0), (40, -12), (35, -22),
           (28, -32), (18, -34), (13, -25), (12, -15), (9, -1), (-8, 5)],
    "EU": [(-10, 36), (-9, 43), (-2, 48), (2, 51), (8, 57), (12, 59),
           (20, 56), (28, 60), (32, 70), (42, 68), (44, 58), (38, 50),
           (30, 46), (26, 40), (22, 36), (16, 40), (8, 44), (0, 40)],
    "AS": [(42, 68), (60, 70), (80, 73), (105, 76), (130, 72), (155, 68),
           (175, 65), (165, 60), (155, 50), (142, 42), (130, 34),
           (122, 30), (114, 22), (106, 10), (100, 8), (94, 16), (88, 22),
           (80, 12), (74, 8), (68, 22), (58, 25), (50, 30), (44, 38)],
    "OC": [(113, -22), (118, -32), (128, -32), (138, -35), (146, -39),
           (150, -37), (153, -28), (148, -20), (142, -11), (134, -12),
           (126, -14), (118, -20)],
}
# (story, lon, lat, dx, dy) — dx/dy nudge clustered pins apart; a leader
# line joins the true point to a nudged pin. V3: #3 moves to Jiuquan
# (100E, 41N, Shenzhou launch site — old pin 4 slot); #4 moves to Kyiv
# (30.5E, 50.4N), which shares its TRUE point with #25 ("Kyiv asks NATO
# for 40 jets") — parked apart with leader lines (#4 nudge -26,-2 vs
# #25 -14,+1; full 30-pin pairwise check: closest pair is the
# pre-existing v2.1 (1,9) at 11.7px; #4's closest neighbour is #25 at
# 12.4px. NOTE: first choice (8,-20) put #4 4.8px from #28 Estonia and
# was rejected — the (8,-20) slot is #28's neighbourhood, not free.)
# Iowa pin is state-level approx (Fura gave "Iowa" only).
PINS = [
    # V2 round 2: first nudges still left the Europe/Middle East cluster
    # (21 pins in an 81x24px box) stacked. New nudges park each pin on
    # its own slot on rings around the cluster (>=11px apart, verified
    # by pairwise distance in the build notes); leader lines join the
    # true point to the parked pin.
    (1, 50.0, 26.6, 30, 16), (2, 31.2, 30.0, -45, 18),
    (3, 100.0, 41.0, 0, -12), (4, 30.5, 50.4, -26, -2),
    (5, 34.5, 31.5, 0, 22), (6, 90.4, 23.8, 10, 10),
    (7, -93.0, 42.0, 0, 0), (8, 160.0, -9.0, 0, 0),
    (9, 56.0, 26.0, 33, 19), (10, -77.0, 38.9, 14, 12),
    (11, 23.7, 38.0, -6, 20), (12, 37.6, 55.7, 16, -9),
    (13, 44.4, 33.3, 24, -18), (14, 4.35, 50.85, -26, -2),
    (15, 40.7, 36.5, 34, 4), (16, 21.0, 52.2, -25, -11),
    (17, 20.0, 32.1, -20, 10), (18, 77.2, 28.6, -20, 14),
    (19, 29.0, 1.0, -12, 12), (20, 37.8, 48.0, 2, 1),
    (21, 34.5, 31.5, 22, 20), (22, 28.7, 50.25, -19, -15),
    (23, 30.7, 46.5, 4, 12), (24, 4.35, 50.85, -16, 18),
    (25, 30.5, 50.4, -14, 1), (26, 12.6, 55.7, 18, -10),
    (27, -3.7, 40.4, -28, 8), (28, 24.7, 59.4, 17, -9),
    (29, -75.5, 10.4, 0, 0), (30, 12.5, 41.9, -16, 1),
]

# Map index (real story numbers grouped by region — Fura's "1-5 Middle
# East…" ranges were an example only; these are the ACTUAL numbers).
# V3: EAST ASIA loses 4 (Shenzhou is hero 3, EAST ASIA) -> "3";
# EUROPE gains 4 (mini 4 Kyiv) -> "4·12·14·16·20·22-28". The range
# uses a hyphen, not the v2 en dash: at 10pt the en-dash form measures
# 94.5px vs the 92.8px Audit cap for the EUROPE cell (label 42.2px +
# numbers must fit 164px); the hyphen form is 92.3px and fits, ending
# at 159.5px in the 164px cell. WORLD & SPACE stays "30".
REGION_INDEX = [
    ("EUROPE", "4·12·14·16·20·22-28"),
    ("MIDDLE EAST", "1·5·9·13·15·21"),
    ("AFRICA", "2·19"),
    ("EAST ASIA", "3"),
    ("SOUTH ASIA", "6·18"),
    ("N. AMERICA", "7·10"),
    ("LATIN AMERICA", "29"),
    ("OCEANIA", "8"),
    ("WORLD & SPACE", "30"),
]


# ---------------------------------------------------------------- drawing
def badge(draw, x, y, label, size=11):
    fnt = load_font(True, size)
    w = int(draw.textlength(label, font=fnt)) + 12
    draw.rounded_rectangle([x, y, x + w, y + size + 6], radius=3,
                           fill=BADGE_FILL[label])
    draw.text((x + 6, y + 3), label, font=fnt, fill=WHITE)
    return w


def hero_icon(draw, kind, cx, cy, s):
    if kind == "shield":  # cyberattack: shield + lightning bolt
        draw.polygon([(cx - s, cy - s + 6), (cx + s, cy - s + 6),
                      (cx + s, cy), (cx, cy + s + 6), (cx - s, cy)],
                     outline=INK, width=3)
        draw.polygon([(cx + 4, cy - s + 12), (cx - 8, cy + 2),
                      (cx - 1, cy + 2), (cx - 4, cy + s - 2),
                      (cx + 9, cy - 2), (cx + 1, cy - 2)], fill=RED)
    elif kind == "court":  # courthouse: pediment + columns
        draw.polygon([(cx - s, cy - s // 2), (cx + s, cy - s // 2),
                      (cx, cy - s)], fill=INK)
        for k in (-1, 0, 1):
            draw.rectangle([cx + k * (s // 2) - 3, cy - s // 2 + 3,
                            cx + k * (s // 2) + 3, cy + s // 2], fill=INK)
        draw.rectangle([cx - s, cy + s // 2, cx + s, cy + s // 2 + 5],
                       fill=INK)
        draw.rectangle([cx - 5, cy + 2, cx + 5, cy + s // 2], fill=RED)
    elif kind == "tanker":  # tanker + spiked mine
        draw.polygon([(cx - s, cy + s // 4), (cx + s, cy + s // 4),
                      (cx + s - 8, cy + s // 2), (cx - s + 8, cy + s // 2)],
                     fill=INK)
        draw.rectangle([cx - s + 6, cy - s // 2, cx - 2, cy + s // 4],
                       fill=RED)
        draw.rectangle([cx + 2, cy - s // 3, cx + s - 6, cy + s // 4],
                       fill=GREY)
        mx, my, r = cx + s + 2, cy - s // 2, 7
        for ang in range(0, 360, 45):
            import math
            a = math.radians(ang)
            draw.line([mx + int(r * 0.7 * math.cos(a)),
                       my + int(r * 0.7 * math.sin(a)),
                       mx + int((r + 4) * math.cos(a)),
                       my + int((r + 4) * math.sin(a))], fill=RED, width=2)
        draw.ellipse([mx - r, my - r, mx + r, my + r], fill=RED)
        draw.line([cx - s - 4, cy + s // 2 + 7, cx + s + 10, cy + s // 2 + 7],
                  fill=(31, 78, 121), width=3)


def hero_illustration(draw, kind, x0, y0, w, h):
    """Vector illustration panel (Pillow primitives only, no assets).
    Panel is x0..x0+w, y0..y0+h (96x48 in the hero card)."""
    if kind == "refinery":  # oil refinery towers + flame, dusk sky
        draw.rectangle([x0, y0, x0 + w, y0 + h], fill=(58, 36, 28))
        draw.ellipse([x0 + w - 26, y0 + 2, x0 + w - 6, y0 + 22],
                     fill=(214, 120, 40))
        for tx, tw, th in ((6, 12, 30), (24, 10, 38), (40, 12, 26)):
            draw.rectangle([x0 + tx, y0 + h - th, x0 + tx + tw, y0 + h],
                           fill=(26, 20, 16))
            draw.rectangle([x0 + tx + 2, y0 + h - th - 6, x0 + tx + tw - 2,
                            y0 + h - th], fill=(26, 20, 16))
        draw.polygon([(x0 + 62, y0 + 8), (x0 + 70, y0 + 20),
                      (x0 + 66, y0 + 20), (x0 + 72, y0 + 30),
                      (x0 + 58, y0 + 30), (x0 + 64, y0 + 20),
                      (x0 + 60, y0 + 20)], fill=(255, 176, 0))
        draw.polygon([(x0 + 64, y0 + 16), (x0 + 68, y0 + 24),
                      (x0 + 66, y0 + 24), (x0 + 69, y0 + 30),
                      (x0 + 61, y0 + 30)], fill=(230, 57, 25))
        draw.rectangle([x0, y0 + h - 4, x0 + w, y0 + h], fill=(26, 20, 16))
    elif kind == "blast":  # fuel tanker + explosion burst & smoke
        draw.rectangle([x0, y0, x0 + w, y0 + h], fill=(48, 44, 56))
        cx, cy, r = x0 + 66, y0 + 16, 13
        pts = []
        import math
        for k in range(16):
            a = math.radians(k * 22.5)
            rr = r if k % 2 == 0 else r * 0.45
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        draw.polygon(pts, fill=(255, 176, 0))
        draw.polygon([(cx - 6, cy - 6), (cx + 6, cy - 6), (cx, cy + 8)],
                     fill=(230, 57, 25))
        draw.ellipse([x0 + 78, y0 + 4, x0 + 92, y0 + 16], fill=(150, 148, 142))
        draw.ellipse([x0 + 84, y0 + 12, x0 + 94, y0 + 22], fill=(110, 108, 102))
        draw.rounded_rectangle([x0 + 8, y0 + 26, x0 + 62, y0 + 38],
                               radius=5, fill=(230, 230, 225))
        draw.rectangle([x0 + 62, y0 + 28, x0 + 78, y0 + 38], fill=(163, 22, 33))
        draw.ellipse([x0 + 16, y0 + 38, x0 + 26, y0 + 46], fill=(26, 26, 26))
        draw.ellipse([x0 + 58, y0 + 38, x0 + 68, y0 + 46], fill=(26, 26, 26))
        draw.rectangle([x0, y0 + h - 3, x0 + w, y0 + h], fill=(26, 26, 26))
    elif kind == "rocket":  # V3 Shenzhou-24: rocket + orbit ring, space
        draw.rectangle([x0, y0, x0 + w, y0 + h], fill=(12, 24, 48))
        for sx, sy in ((6, 6), (20, 12), (88, 8), (76, 20), (12, 30),
                       (90, 34), (34, 4)):
            draw.ellipse([x0 + sx, y0 + sy, x0 + sx + 2, y0 + sy + 2],
                         fill=WHITE)
        draw.ellipse([x0 + 8, y0 + 4, x0 + w - 8, y0 + h - 4],
                     outline=(255, 176, 0), width=2)
        draw.ellipse([x0 + 4, y0 + h - 16, x0 + 20, y0 + h - 2],
                     fill=(120, 140, 160))
        draw.polygon([(x0 + 56, y0 + 6), (x0 + 63, y0 + 15),
                      (x0 + 59, y0 + 27), (x0 + 52, y0 + 18)], fill=WHITE)
        draw.polygon([(x0 + 52, y0 + 18), (x0 + 48, y0 + 24),
                      (x0 + 53, y0 + 25)], fill=WHITE)
        draw.polygon([(x0 + 59, y0 + 27), (x0 + 63, y0 + 24),
                      (x0 + 60, y0 + 31)], fill=WHITE)
        draw.polygon([(x0 + 53, y0 + 27), (x0 + 59, y0 + 27),
                      (x0 + 56, y0 + 38)], fill=(255, 176, 0))
    elif kind == "court":  # courthouse, white pillars + gavel, navy panel
        draw.rectangle([x0, y0, x0 + w, y0 + h], fill=(31, 56, 100))
        draw.polygon([(x0 + 8, y0 + 16), (x0 + w - 8, y0 + 16),
                      (x0 + w // 2, y0 + 4)], fill=WHITE)
        for k in range(4):
            px = x0 + 14 + k * 20
            draw.rectangle([px, y0 + 18, px + 7, y0 + 38], fill=WHITE)
        draw.rectangle([x0 + 8, y0 + 38, x0 + w - 8, y0 + 42], fill=WHITE)
        draw.rectangle([x0 + w // 2 - 6, y0 + 28, x0 + w // 2 + 6, y0 + 38],
                       fill=(163, 22, 33))
        draw.line([x0 + w - 22, y0 + 8, x0 + w - 8, y0 + 20], fill=(255, 176, 0),
                  width=3)
        draw.rectangle([x0 + w - 24, y0 + 6, x0 + w - 14, y0 + 12],
                       fill=(255, 176, 0))


def mini_icon(draw, kind, x, y, s, color):
    draw.rounded_rectangle([x, y, x + s, y + s], radius=2, fill=color)
    wht = WHITE
    if kind == "missile":
        draw.polygon([(x + 3, y + s - 3), (x + s - 3, y + 3),
                      (x + s - 6, y + s - 3)], fill=wht)
    elif kind == "chart":
        for k, hh in enumerate((5, 9, 12)):
            draw.rectangle([x + 3 + k * 4, y + s - 2 - hh,
                            x + 5 + k * 4, y + s - 2], fill=wht)
    elif kind == "jet":
        draw.polygon([(x + 2, y + s // 2), (x + s - 2, y + 3),
                      (x + s - 5, y + s // 2), (x + s - 2, y + s - 3)],
                     fill=wht)
    elif kind == "ship":
        draw.polygon([(x + 2, y + s - 6), (x + s - 2, y + s - 6),
                      (x + s - 4, y + s - 2), (x + 4, y + s - 2)], fill=wht)
        draw.line([x + s // 2, y + 3, x + s // 2, y + s - 6], fill=wht,
                  width=2)
    elif kind == "pct":
        fnt = load_font(True, 10)
        draw.text((x + 3, y + 2), "%", font=fnt, fill=wht)
    elif kind == "chip":
        draw.rectangle([x + 3, y + 3, x + s - 3, y + s - 3], outline=wht,
                       width=2)
        draw.rectangle([x + 6, y + 6, x + s - 6, y + s - 6], fill=wht)
    elif kind == "trophy":
        draw.polygon([(x + 3, y + 3), (x + s - 3, y + 3), (x + s - 5, y + 9),
                      (x + 5, y + 9)], fill=wht)
        draw.rectangle([x + s // 2 - 1, y + 9, x + s // 2 + 1, y + s - 4],
                       fill=wht)
        draw.rectangle([x + 4, y + s - 4, x + s - 4, y + s - 2], fill=wht)
    elif kind == "ball":
        draw.ellipse([x + 3, y + 3, x + s - 3, y + s - 3], outline=wht,
                     width=2)
        draw.ellipse([x + s // 2 - 2, y + s // 2 - 2, x + s // 2 + 2,
                      y + s // 2 + 2], fill=wht)
    elif kind == "bars":
        for k, hh in enumerate((5, 8, 11)):
            draw.rectangle([x + 3 + k * 4, y + s - 2 - hh,
                            x + 5 + k * 4, y + s - 2], fill=wht)
    elif kind == "cross":
        draw.rectangle([x + s // 2 - 2, y + 2, x + s // 2 + 2, y + s - 2],
                       fill=wht)
        draw.rectangle([x + 2, y + s // 2 - 2, x + s - 2, y + s // 2 + 2],
                       fill=wht)
    elif kind == "rocket":  # new: launch vehicle + flame
        draw.polygon([(x + s // 2, y + 1), (x + s // 2 + 3, y + 6),
                      (x + s // 2 - 3, y + 6)], fill=wht)
        draw.rectangle([x + s // 2 - 3, y + 6, x + s // 2 + 3, y + 11],
                       fill=wht)
        draw.polygon([(x + s // 2 - 3, y + 8), (x + s // 2 - 6, y + 12),
                      (x + s // 2 - 3, y + 12)], fill=wht)
        draw.polygon([(x + s // 2 + 3, y + 8), (x + s // 2 + 6, y + 12),
                      (x + s // 2 + 3, y + 12)], fill=wht)
        draw.polygon([(x + s // 2 - 2, y + 12), (x + s // 2 + 2, y + 12),
                      (x + s // 2, y + s - 1)], fill=(255, 176, 0))
    elif kind == "flame":  # new: flame (strike / fire)
        draw.polygon([(x + s // 2, y + 1), (x + s - 2, y + 9),
                      (x + s // 2 + 2, y + 9), (x + s // 2 + 4, y + s - 2),
                      (x + 2, y + 9), (x + s // 2 - 2, y + 9)], fill=wht)
    elif kind == "blast":  # new: explosion starburst
        import math
        cx, cy, r = x + s // 2, y + s // 2, 6
        pts = []
        for k in range(12):
            a = math.radians(k * 30)
            rr = r if k % 2 == 0 else r * 0.45
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        draw.polygon(pts, fill=wht)
    elif kind == "scale":  # new: treaty / balance scales
        draw.line([x + s // 2, y + 2, x + s // 2, y + s - 3], fill=wht,
                  width=2)
        draw.line([x + 2, y + 4, x + s - 2, y + 4], fill=wht, width=2)
        draw.polygon([(x + 1, y + 9), (x + 5, y + 9), (x + 3, y + 12)],
                     fill=wht)
        draw.polygon([(x + s - 5, y + 9), (x + s - 1, y + 9),
                      (x + s - 3, y + 12)], fill=wht)
        draw.rectangle([x + 3, y + s - 3, x + s - 3, y + s - 1], fill=wht)
    elif kind == "drop":  # new: oil drop
        draw.polygon([(x + s // 2, y + 1), (x + s - 3, y + 9),
                      (x + s // 2, y + s - 1), (x + 3, y + 9)], fill=wht)


def masthead(draw, tr):
    draw.rectangle([0, 0, W, 7], fill=RED)
    f_micro = load_font(True, 11)
    tr.put(draw, (24, 13), ["ONE DAY OF WORLD NEWS, ONE PICTURE"], f_micro,
           INK, label="micro-l")
    right = "30 STORIES · 9 REGIONS · ALL FROM THIS WEDNESDAY"
    w = draw.textlength(right, font=f_micro)
    tr.put(draw, (W - 24 - w, 13), [right], f_micro, INK, label="micro-r")
    size = 58
    while size > 40:
        f_date = load_font(True, size, serif=True)
        if draw.textlength("WEDNESDAY 25 NOVEMBER 2026", font=f_date) <= 976:
            break
        size -= 2
    date = "WEDNESDAY 25 NOVEMBER 2026"
    w = draw.textlength(date, font=f_date)
    tr.put(draw, ((W - w) / 2, 30), [date], f_date, INK, label="date")
    draw.line([24, 94, W - 24, 94], fill=INK, width=2)
    draw.line([24, 97, W - 24, 97], fill=INK, width=1)
    f_sub = load_font(False, 14, serif=True, italic=True)
    sub = ("Houthis Claim Drone Strike on Ras Tanura & Riyadh; Cairo "
           "Tanker Blast Kills 31; Shenzhou-24 Docks, 1st Pakistani "
           "in Space")
    lines = wrap_text(draw, sub, f_sub, 976)
    y = tr.put(draw, (24, 102), lines, f_sub, RED, cap=976, label="subdek")
    if len(lines) > 2:
        tr.problems.append(f"TRUNC subdek: {len(lines)} lines")
    f_ed = load_font(True, 11)
    ed = "END OF DAY EDITION · WED 25 NOV 2026"
    w = draw.textlength(ed, font=f_ed)
    tr.put(draw, ((W - w) / 2, 137), [ed], f_ed, INK, label="edition")


def region_ribbon(draw, tr, y0=148, h=22):
    """Full-width ribbon of 9 region pills (Fura spec, exact colours).
    White text, except LATIN AMERICA (#F9A825) which takes dark text."""
    pw = (W - 48 - 8 * 4) / 9
    f_r = load_font(True, 10)
    for i, reg in enumerate(RIBBON_REGIONS):
        x0 = 24 + i * (pw + 4)
        col = REGION_FILL[reg]
        draw.rounded_rectangle([x0, y0, x0 + pw, y0 + h], radius=4, fill=col)
        txt_col = INK if reg in DARK_TEXT_REGIONS else WHITE
        w = draw.textlength(reg, font=f_r)
        tr.put(draw, (x0 + (pw - w) / 2, y0 + 5), [reg], f_r, txt_col,
               cap=pw - 4, label=f"ribbon{i}")
    return y0 + h


def numbers_band(draw, tr, y0=174, h=60):
    draw.rectangle([24, y0, W - 24, y0 + h], fill=RED)
    draw.rectangle([24, y0, W - 24, y0 + h], outline=INK, width=1)
    cw = (W - 48) / 6
    f_lab = load_font(False, 9)
    # Pick every column's number font FIRST, then baseline-align: the
    # old top-anchored drawing put the 20pt "1ST PAKISTANI" baseline
    # ~6px above the 27pt numbers (measured: glyph bottom y197 vs
    # y201-203 for the other five; labels themselves were already at
    # identical y, so the number's bigger gap to its labels was the
    # visible misalignment). Shifting each number down by
    # (max_ascent - its ascent) puts all six baselines at y0+29 while
    # every label line stays at y0+34 / y0+45, wording unchanged.
    # V3: shrink floor extended 20 -> 15pt. "4 DRONES DOWNED" (15 chars)
    # measures 198.9px at 20pt vs the ~152.7px column cap and fits only
    # at 15pt (149.2px); "14 ECONOMIES" fits at 20pt (150.1px). The
    # baseline alignment from v2.1 is unchanged (max_ascent - ascent
    # shift, all baselines at y0+29) — the smaller font just shifts
    # further down by the same rule, so all six columns stay aligned.
    cols = []
    for num, lab in NUMBERS:
        size = 27
        while size > 15:
            f_n = load_font(True, size)
            if draw.textlength(num, font=f_n) <= cw - 10:
                break
            size -= 1
        cols.append((num, lab, load_font(True, size)))
    max_asc = max(f.getmetrics()[0] for _, _, f in cols)
    for i, (num, lab, f_n) in enumerate(cols):
        x0 = 24 + i * cw
        if i:
            draw.line([x0, y0 + 8, x0, y0 + h - 8], fill=WHITE, width=1)
        w = draw.textlength(num, font=f_n)
        dy = max_asc - f_n.getmetrics()[0]
        tr.put(draw, (x0 + (cw - w) / 2, y0 + 4 + dy), [num], f_n, WHITE,
               cap=cw - 8, label=f"num{i}")
        for j, ln in enumerate(lab):
            w2 = draw.textlength(ln, font=f_lab)
            tr.put(draw, (x0 + (cw - w2) / 2, y0 + 34 + j * 11), [ln],
                   f_lab, WHITE, cap=cw - 6, label=f"numlab{i}")
    return y0 + h


def timeline(draw, tr, y0=240):
    # V2: FULL DAY 25 Nov (UTC), not the overnight window — the old
    # "OVERNIGHT CYCLE — 22:00-01:45 UTC" header contradicted END OF DAY.
    # Ticks use ONLY times sourced in RESEARCH.md (refresh section):
    # Shenzhou docks 03:56 UTC per Fura's v3 spec (v2.1 said 04:56 —
    # CONFLICT flagged in BUILD_REPORT.md), Hormuz claim 09:46, USTR
    # tariffs ~13:00, UCL late kick-offs 19:00. Chess 14:00 / UCL early
    # 16:45 omitted — their labels would collide with the 13:00 label
    # at this width.
    f_h = load_font(True, 11)
    tr.put(draw, (24, y0), ["FULL DAY — 25 NOVEMBER 2026 (UTC)"], f_h, INK,
           label="tl-h")
    f_n = load_font(False, 9)
    note = "Only sourced times labelled"
    w = draw.textlength(note, font=f_n)
    tr.put(draw, (W - 24 - w, y0 + 1), [note], f_n, GREY, label="tl-note")
    y_line = y0 + 18
    draw.line([24, y_line, W - 24, y_line], fill=INK, width=2)
    ticks = [(0.0, "00:00 Day opens"), (0.164, "03:56 Shenzhou docks"),
             (0.407, "09:46 Hormuz claim"),
             (0.542, "~13:00 Tariffs unveiled"),
             (0.792, "19:00 UCL late KOs"), (1.0, "24:00 Closed")]
    f_t = load_font(True, 9)
    for frac, lab in ticks:
        x = 24 + frac * (W - 48)
        draw.line([x, y_line - 4, x, y_line + 4], fill=RED, width=3)
        if lab:
            w = draw.textlength(lab, font=f_t)
            if frac >= 0.9:
                lx = W - 24 - w
            else:
                lx = x
            tr.put(draw, (lx, y_line + 7), [lab], f_t, INK, cap=200,
                   label=f"tl-{frac}")
    return y0 + 28


def hero(draw, tr, x0, y0, w, h, st, num):
    # V2: top bar uses the story's region colour; left side holds a
    # 96x48 vector illustration panel (y0+26..y0+74); head sits right of
    # it and MUST stay 2 lines (a 3rd line collides with the fact);
    # fact starts at y0+80, below the panel, badge at the card bottom.
    col = REGION_FILL[st["region"]]
    draw.rectangle([x0, y0, x0 + w, y0 + h], fill=CARD, outline=INK, width=2)
    draw.rectangle([x0, y0, x0 + w, y0 + 20], fill=col)
    f_tag = load_font(True, 11)
    tr.put(draw, (x0 + 8, y0 + 4), [f"{num} · {st['tag']}"], f_tag, WHITE,
           label=f"herotag{num}")
    hero_illustration(draw, st["illustration"], x0 + 8, y0 + 26, 96, 48)
    tr.boxes.append((f"icon{num}", x0 + 8, y0 + 26, x0 + 104, y0 + 74))
    f_head = load_font(True, 19)
    hl = wrap_text(draw, st["head"], f_head, w - 120)
    y = tr.put(draw, (x0 + 112, y0 + 28), hl, f_head, INK, cap=w - 120,
               label=f"herohead{num}")
    if len(hl) > 2:
        tr.problems.append(f"TRUNC herohead{num}: '{st['head']}' "
                           f"({len(hl)} lines, max 2)")
    f_fact = load_font(False, 12.5)
    fl = wrap_text(draw, st["fact"], f_fact, w - 16)
    y = tr.put(draw, (x0 + 8, y0 + 80), fl, f_fact, INK, cap=w - 16,
               label=f"herofact{num}")
    if len(fl) > 2:
        tr.problems.append(f"TRUNC herofact{num}: '{st['fact']}'")
    bw = badge(draw, x0 + 8, y0 + h - 24, st["badge"], size=11)
    f_src = load_font(False, 10.5)
    tr.put(draw, (x0 + 8 + bw + 8, y0 + h - 22), [st["src"]], f_src, GREY,
           label=f"herosrc{num}")


def world_map(draw, tr, x0, y0, w, h):
    draw.rectangle([x0, y0, x0 + w, y0 + h], fill=MAP_BG, outline=INK,
                   width=1)
    f_lab = load_font(True, 10.5)
    tr.put(draw, (x0 + 8, y0 + 4),
           ["WHERE IT HAPPENED — 30 PINS = STORY NUMBERS"], f_lab, INK,
           label="maplabel")
    mx0, my0, mw, mh = x0, y0 + 20, w, h - 20

    def px(lon, lat):
        return mx0 + (lon + 180) / 360 * mw, my0 + (75 - lat) / 130 * mh
    for poly in LAND.values():
        draw.polygon([px(lo, la) for lo, la in poly], fill=MAP_FILL)
    f_pin = load_font(True, 7)
    for num, lon, lat, dx, dy in PINS:
        tx, ty = px(lon, lat)
        cx, cy = tx + dx, ty + dy
        if dx or dy:
            draw.line([tx, ty, cx, cy], fill=GREY, width=1)
            draw.ellipse([tx - 2, ty - 2, tx + 2, ty + 2], fill=RED)
        draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=RED,
                     outline=WHITE, width=1)
        draw.text((cx, cy), str(num), font=f_pin, fill=WHITE, anchor="mm")


def region_index_strip(draw, tr, x0, y0, w, h=34):
    """Numbered region index directly UNDER the map (same right column).

    Placement note: a narrow index column LEFT of the map was evaluated
    first and rejected — 9 regions with full number lists cannot fit a
    ~104px column at >=10pt (EUROPE alone is 25 chars: "12·14·16·20·
    22–28" wraps to 2 lines per region, 9 regions x 2 lines x 11px =
    ~200px > the 112px map height, and shrinking the map to ~370px
    would crush the already-tight Europe/Middle East pins). The strip
    below the map fits all 9 regions at 10pt in 3 columns x 3 rows.
    """
    draw.rectangle([x0, y0, x0 + w, y0 + h], fill=CARD, outline=EDGE, width=1)
    f_r = load_font(True, 10)
    f_n = load_font(False, 10)
    cw = w / 3
    for i, (reg, nums) in enumerate(REGION_INDEX):
        c, r = divmod(i, 3)
        xx = x0 + c * cw
        yy = y0 + 4 + r * 11
        col = REGION_FILL[reg]
        draw.rectangle([xx + 6, yy + 1, xx + 16, yy + 10], fill=col)
        # Label + numbers share the cell; numbers cap is the remaining
        # width (measured: longest entry MIDDLE EAST 139.5px < 140 avail).
        tr.put(draw, (xx + 20, yy), [reg], f_r, INK, cap=cw - 70,
               label=f"idx-r{i}")
        nw = draw.textlength(reg, font=f_r)
        nx = xx + 20 + nw + 5
        tr.put(draw, (nx, yy), [nums], f_n, INK,
               cap=(x0 + (c + 1) * cw - 4) - nx, label=f"idx-n{i}")


def minis_grid(draw, tr, y0=592):
    # V2 fonts +15-20%: head 12->14, fact 10->12, kick 9->10, src 8->9.
    # Card height 100->104; head MUST stay <=2 lines at 14pt (a 3rd line
    # would collide with the fact), so the fact y is computed from the
    # actual head lines and the source sits at the card bottom.
    cw, gap, ch = 190, 6, 104
    f_h = load_font(True, 14)
    tr.put(draw, (24, y0 - 16), ["SECONDARY — 10 NUMBERED STORIES"], f_h,
           INK, label="mini-h")
    # Verification legend, right of the minis header.
    f_l = load_font(True, 9)
    items = [("CONFIRMED", (30, 107, 58)), ("REPORTED", (47, 75, 124)),
             ("CLAIM", (180, 83, 9))]
    lx = W - 24
    for lab, col in reversed(items):
        w = draw.textlength(lab, font=f_l)
        lx -= w
        tr.put(draw, (lx, y0 - 15), [lab], f_l, INK, label=f"leg-{lab}")
        lx -= 14
        draw.rectangle([lx, y0 - 14, lx + 10, y0 - 4], fill=col)
        lx -= 8
    f_kick = load_font(True, 10)
    f_head = load_font(True, 14)
    f_fact = load_font(False, 12)
    f_src = load_font(False, 9)
    for idx, st in enumerate(MINIS):
        col = REGION_FILL[st["region"]]
        r, c = divmod(idx, 5)
        x0 = 24 + c * (cw + gap)
        yy = y0 + r * (ch + 6)
        draw.rectangle([x0, yy, x0 + cw, yy + ch], fill=CARD, outline=EDGE,
                       width=1)
        draw.rectangle([x0, yy, x0 + 4, yy + ch], fill=col)
        mini_icon(draw, st["icon"], x0 + 8, yy + 5, 15, col)
        tr.boxes.append((f"minicon{idx}", x0 + 8, yy + 5, x0 + 23, yy + 20))
        kick = f"{st['num']} · {st['kick']}"
        tr.put(draw, (x0 + 27, yy + 6), [kick], f_kick, col,
               label=f"minikick{idx}")
        bw = badge(draw, x0 + cw - 4 - int(
            draw.textlength(st["badge"], font=load_font(True, 7.5))) - 12,
            yy + 4, st["badge"], size=7.5)
        hl = wrap_text(draw, st["head"], f_head, cw - 16)
        tr.put(draw, (x0 + 8, yy + 22), hl[:2], f_head, INK, cap=cw - 16,
               label=f"minihead{idx}")
        if len(hl) > 2:
            tr.problems.append(f"TRUNC minihead{idx}: '{st['head']}' "
                               f"({len(hl)} lines, max 2)")
        fl = wrap_text(draw, st["fact"], f_fact, cw - 16)
        fact_y = yy + 22 + len(hl[:2]) * 17 + 4
        tr.put(draw, (x0 + 8, fact_y), fl[:2], f_fact, GREY, cap=cw - 16,
               label=f"minifact{idx}")
        if len(fl) > 2:
            tr.problems.append(f"TRUNC minifact{idx}: '{st['fact']}'")
        tr.put(draw, (x0 + 8, yy + ch - 14), [st["src"]], f_src, GREY,
               label=f"minisrc{idx}")
    return y0 + 2 * ch + 6


def also_block(draw, tr, y0=836):
    # V2: body 10->12pt, row step 15->14. The number is a small pill
    # filled with the story's region colour (white text; dark text on
    # the yellow LATIN AMERICA pill) instead of plain red text.
    f_h = load_font(True, 13)
    tr.put(draw, (24, y0 - 16),
           ["ALSO ON WEDNESDAY 25 NOVEMBER — 17 MORE STORIES"], f_h, INK,
           label="also-h")
    f_n = load_font(True, 10)
    f_b = load_font(False, 12)
    cols = [ALSO[0:6], ALSO[6:12], ALSO[12:17]]
    col_w = 318
    for ci, col in enumerate(cols):
        x0 = 24 + ci * (col_w + 10)
        for ri, (num, txt, region) in enumerate(col):
            yy = y0 + ri * 14
            ncol = REGION_FILL[region]
            nlab = f"{num}"
            nw = draw.textlength(nlab, font=f_n)
            pw = nw + 10
            draw.rounded_rectangle([x0, yy, x0 + pw, yy + 13], radius=3,
                                   fill=ncol)
            tcol = INK if region in DARK_TEXT_REGIONS else WHITE
            tr.put(draw, (x0 + 5, yy + 1), [nlab], f_n, tcol,
                   label=f"alson{num}")
            tr.put(draw, (x0 + pw + 4, yy), [txt], f_b, INK,
                   cap=col_w - pw - 8, label=f"also{num}")
    return y0 + 6 * 14


def date_check(draw, tr, y0=922, h=72):
    # V2: the right-hand "NOT YET — AT 01:45 UTC" box is REMOVED entirely
    # (end-of-day edition: nothing is "not yet") and the LEFT OUT column
    # widens to the full box in two columns. V3: body 12->11pt so 7
    # items fit in 4 rows (see below); header stays 13pt.
    # The end-of-day closing line sits in the header, right-aligned.
    # V3: LEFT OUT grows to 7 items (Huawei verdict + Riyadh tower
    # strike added, both Tue 24 Nov). The 72px box holds 4 rows only at
    # 11pt body (step 13px): rows start y0+21, last glyph bottom
    # y0+71, 1px inside the box edge. Entries shortened only by
    # dropping non-essential words; every date/number kept.
    draw.rectangle([24, y0, W - 24, y0 + h], fill=CARD, outline=INK, width=1)
    f_h = load_font(True, 13)
    f_b = load_font(False, 11)
    tr.put(draw, (36, y0 + 5), ["DATE CHECK — LEFT OUT (NOT 25 NOV)"],
           f_h, RED, label="dc-hl")
    f_e = load_font(True, 11)
    ed = "EDITION CLOSED — END OF DAY 25 NOV"
    w = draw.textlength(ed, font=f_e)
    # Right-aligned 12px inside the box (was flush to the border, looked
    # clipped against the box edge).
    tr.put(draw, (W - 36 - w, y0 + 7), [ed], f_e, INK, label="dc-ed")
    left = [
        "Nvidia Monday surge (+30%) — Mon 23 Nov",
        "COP31 collapse — ended Sun 22 Nov",
        "Alcaraz ATP Finals title — Sun 22 Nov",
        "Huawei verdict (10 of 12 counts) — Tue 24 Nov",
    ]
    right = [
        "Senegal AFCON ruling (CAS) — Tue 24 Nov",
        "Real Madrid 5–1 PSV, UCL — Tue 24 Nov",
        "Riyadh tower strike (11 wounded) — Tue 24 Nov",
    ]
    y = y0 + 21
    for ln in left:
        y = tr.put(draw, (36, y), [ln], f_b, INK, cap=460, label="dc-l")
    y = y0 + 21
    for ln in right:
        y = tr.put(draw, (524, y), [ln], f_b, INK, cap=460, label="dc-r")
    return y0 + h


def footer(draw, tr, y0=994):
    f_l = load_font(False, 10)
    leg = ("LEGEND: CONFIRMED = multi-source verified · REPORTED = "
           "single-source / analysis · CLAIM = asserted, denied or unverified")
    w = draw.textlength(leg, font=f_l)
    tr.put(draw, ((W - w) / 2, y0), [leg], f_l, INK, label="legend")
    f_s = load_font(False, 9)
    src = ("Sources: Reuters · AP · ISW · WHO · SPA · "
           "Al Jazeera · Egypt Interior Min. · AFP · Wires — "
           "25 Nov 2026 · END OF DAY EDITION")
    w = draw.textlength(src, font=f_s)
    tr.put(draw, ((W - w) / 2, y0 + 14), [src], f_s, GREY, label="sources")


def render(path):
    img = Image.new("RGB", (W, H), PAPER)
    draw = ImageDraw.Draw(img)
    tr = Audit()
    masthead(draw, tr)
    region_ribbon(draw, tr, y0=148, h=22)
    numbers_band(draw, tr, y0=174, h=60)
    timeline(draw, tr, y0=240)
    # Asymmetric middle: left 2 stacked heroes, right map + region index
    # strip + 3rd hero. Vertical budget (1024 total): masthead 0-148,
    # ribbon 148-170, numbers 174-234, timeline 240-268, middle 278-570,
    # minis 592-806, ALSO 836-920, date check 922-994, footer 998-1021.
    hero(draw, tr, 24, 278, 476, 136, HEROES[0], 1)
    hero(draw, tr, 24, 420, 476, 136, HEROES[1], 2)
    world_map(draw, tr, 508, 278, 492, 112)
    region_index_strip(draw, tr, 508, 394, 492, 34)
    hero(draw, tr, 508, 434, 492, 136, HEROES[2], 3)
    minis_grid(draw, tr, y0=592)
    also_block(draw, tr, y0=836)
    date_check(draw, tr, y0=922, h=72)
    footer(draw, tr, y0=998)
    tr.check_overlaps()
    img.save(path, "PNG", optimize=True)
    small = img.copy()
    small.thumbnail((300, 300), Image.LANCZOS)
    small.save(path.replace("entry.png", "entry-300px.png"), "PNG",
               optimize=True)
    return tr


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "entry.png"
    tr = render(out)
    size = os.path.getsize(out)
    sha = hashlib.sha256(open(out, "rb").read()).hexdigest()
    im = Image.open(out)
    report = {"path": out, "bytes": size, "sha256": sha,
              "size_px": im.size, "problems": tr.problems,
              "n_boxes": len(tr.boxes)}
    print(json.dumps(report, indent=1))
    if tr.problems:
        sys.exit(1)
    if size > 1048576:
        print("FAIL: over 1 MiB")
        sys.exit(1)


if __name__ == "__main__":
    main()
