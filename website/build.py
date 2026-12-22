# /// script
# requires-python = ">=3.11"
# dependencies = ["markdown-it-py==3.0.0"]
# ///
"""Build the website from the Markdown in gaming-history/ into _site/.

Run: uv run website/build.py
Left off the site on purpose: anything in EXCLUDED.
"""
import json, os, re, shutil
from html import escape as e
from pathlib import Path
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "gaming-history", ROOT / "_site"
P = "personal/"
EXCLUDED = {P + "spending/spending-2017.md", P + "spending/spending-2018.md", P + "completion/shaq-game-log.md",
            P + "rankings/game-of-the-generation.md", P + "rankings/top-games-of-the-decade.md", P + "rankings/top-150-by-category.md"}

NAV = [("index.html", "Home"), ("top-150.html", "Top 150"), ("goty.html", "Game of the Year"),
       ("playtime.html", "Playtime"), ("log.html", "Game log"), ("collection.html", "Collection"), ("guides.html", "Guides")]

# Markdown file -> page. Anything else that is linked becomes plain text.
PAGES = {P + "rankings/top-150-unified.md": "top-150.html", P + "playtime/top-100-most-played.md": "playtime.html",
         P + "playtime/exophase-export-2026-12-07.md": "playtime.html#all", P + "spending/purchase-log.md": "log.html",
         P + "completion/games-beaten-twice.md": "collection.html#replays", P + "collection.md": "collection.html",
         P + "game-of-the-year": "goty.html", P + "game-of-the-year/README.md": "goty.html"}

read = lambda p: (SRC / p).read_text(encoding="utf8")
plain = lambda s: re.sub(r"\*\*|(?<!\w)\*|\*(?!\w)", "", s).strip()
no_emoji = lambda s: re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]\s*", "", s).strip()


def tables(text):
    """Yield (heading, header, rows) for each Markdown table."""
    heading, block = "", []
    for line in text.split("\n") + [""]:
        if line.startswith("|"):
            block.append([c.strip() for c in line.strip().strip("|").split("|")])
            continue
        if len(block) > 2:
            yield heading, block[0], block[2:]
        block = []
        if line.startswith("#"):
            heading = line.lstrip("# ").strip()


def slug(s):
    return re.sub(r"[^\w\- ]", "", plain(s).lower()).strip().replace(" ", "-")


def page(name, title, body, desc="", cls=""):
    up = "../" * name.count("/")
    section = "guides.html" if name.startswith("guides/") else name
    nav = "".join(f'<a href="{up}{h}"{" aria-current=page" if h == section else ""}>{t}</a>' for h, t in NAV)
    full = title if name == "index.html" else f"{title} – Alex's Game Archive"
    out = OUT / name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(full)}</title><meta name="description" content="{e(desc or title)}">
<link rel="icon" href="{up}assets/icon.svg"><link rel="stylesheet" href="{up}assets/style.css"><script defer src="{up}assets/app.js"></script></head>
<body class="{cls}"><a class="skip" href="#main">Skip to content</a>
<header class="top"><a class="brand" href="{up}index.html">Alex's Game Archive</a><nav aria-label="Main">{nav}</nav></header>
<main id="main">{body}</main>
<footer>Built from the Markdown files in <a href="https://github.com/Cyberpunk-277/My_Game_Docs">My_Game_Docs</a>.</footer></body></html>""", encoding="utf8")


def table(header, rows, cls="", attrs=None, numeric=()):
    th = "".join(f'<th scope="col"{" class=n" if i in numeric else ""}>{e(h)}</th>' for i, h in enumerate(header))
    trs = []
    for r, row in enumerate(rows):
        tds = "".join(f'<td class="c{i}{" n" if i in numeric else ""}">{c}</td>' for i, c in enumerate(row))
        trs.append(f"<tr{attrs[r] if attrs else ''}>{tds}</tr>")
    return f'<table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table>'


def bars(items, unit="h"):
    top = max(v for _, v, *_ in items)
    li = "".join(f'<li><span class="lab">{e(n)}</span><span class="track"><i style="width:{v / top * 100:.1f}%"></i></span>'
                 f'<b>{v:,.0f}{unit}</b>{f"<small>{e(x[0])}</small>" if x else ""}</li>' for n, v, *x in items)
    return f'<ol class="bars">{li}</ol>'


def select(key, label, opts):
    o = "".join(f"<option>{e(x)}</option>" for x in opts)
    return f'<label>{label}<select data-key="{key}"><option value="">All</option>{o}</select></label>'


def search(label):
    return f'<label class="grow">{label}<input type="search" data-key="text" autocomplete="off"></label>'


# ---------- load the data ----------
top150 = []
for tier, head, rows in tables(read(P + "rankings/top-150-unified.md")):
    if head[0] == "Rank":
        for r in rows:
            top150.append(dict(rank=int(r[0]), game=plain(r[1]), year=r[2], era=r[3], type=r[4], goty=r[5], hours=r[6], tier=tier))
assert len(top150) == 150



def tidy_note(n):
    """Drop mentions of the lists that aren't on the site."""
    off = re.compile(r"Game of the (Generation|Decade)|Decade score")
    parts = [", ".join(x for x in seg.split(", ") if not off.search(x)) for seg in n.rstrip(".").split("; ")]
    n = "; ".join(x for x in parts if x)
    return n[:1].upper() + n[1:] + "." if n else ""


# Notes come from the last column of the category list, matched by game name.
notes = {}
for _, head, rows in tables(read(P + "rankings/top-150-by-category.md")):
    if head[0] == "Rank":
        for r in rows:
            if r[-1] != "—":
                notes[plain(r[1])] = tidy_note(plain(r[-1]))

goty = {}
for f in sorted((SRC / P / "game-of-the-year").glob("*.md")):
    if f.stem == "README":
        continue
    sections, cur = [], None
    for line in f.read_text(encoding="utf8").split("\n"):
        if line.startswith("## "):
            cur = (no_emoji(line[3:]), []); sections.append(cur)
        elif cur and (m := re.match(r"(?:(\d+)\.|-) (.+)", line)):
            flags = "".join(x for x in "⭐🌐" if x in m[2])
            name, _, score = m[2].replace("⭐", "").replace("🌐", "").strip().partition(" — ")
            cur[1].append((m[1], name.strip(), score.strip(), flags))
    goty[f.stem] = sections
winners = {y: s[0][1][0][1] for y, s in goty.items() if y.isdigit()}

analysis = read(P + "playtime/playtime-analysis.md")
at = {h: (head, rows) for h, head, rows in tables(analysis)}
num = lambda s: float(re.sub(r"[^\d.]", "", s))
pick = lambda start: next(v for k, v in at.items() if re.sub(r"^\d+\. ", "", k).startswith(start))[1]
total_hours = num(next(r[1] for r in pick("Snapshot at a glance") if r[0].startswith("Adjusted playtime")))
platforms = [(plain(r[0]).replace(" (excluding Ubisoft Connect)", ""), num(r[3])) for r in pick("Platform breakdown") if "Total" not in r[0]]
top_games = [(r[1], num(r[2])) for r in pick("All-time most-played")]
franchises = [(r[1], num(r[2]), r[5]) for r in pick("Top franchise totals")]
platinums = pick("PlayStation Platinum")

records = []
export = read(P + "playtime/exophase-export-2026-12-07.md")
for part, plat in zip(re.split(r"<summary>", export)[1:], ["PlayStation", "Xbox", "Steam", "Other"]):
    for _, head, rows in tables(part):
        c = {h: i for i, h in enumerate(head)}
        for r in rows:
            m = re.match(r"(?:(\d+)h)?\s*(?:(\d+)m)?", r[c["Playtime"]])
            mins = int(m[1] or 0) * 60 + int(m[2] or 0) if r[c["Playtime"]] else None
            where = r[c["Platforms"]] if "Platforms" in c else plat
            records.append([r[0].replace("\\|", "|"), where, mins, r[c["Completion %"]], r[-1][:4]])  # last played: year only
assert len(records) == 2095, len(records)
records.sort(key=lambda r: (-(r[2] or -1), r[0].lower()))

log, wish = [], []
wishing = False
for block in re.split(r"(?m)^(?=#{1,2} )", read(P + "spending/purchase-log.md")):
    if block.startswith("# Upcoming"):
        wishing = True
    if block.startswith("## "):
        (wish if wishing else log).append((block.split("\n")[0][3:], next(tables(block))[2]))


def family(p):
    if re.search(r"PS|3DS", p) and "3DS" not in p:
        return "PlayStation"
    return "Xbox" if "Xbox" in p else "Nintendo" if re.search(r"Switch|Wii|3DS", p) else "PC and other"


# ---------- output ----------
shutil.rmtree(OUT, ignore_errors=True)
shutil.copytree(ROOT / "website/assets", OUT / "assets")
(OUT / ".nojekyll").touch()
(OUT / "records.json").write_text(json.dumps(records, ensure_ascii=False, separators=(",", ":")), encoding="utf8")

# Guides
md = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"])
guide_files = [f.relative_to(SRC).as_posix() for d in ("franchises", "industry") for f in sorted((SRC / d).rglob("*.md")) if f.name != "README.md"]
guide_files += [P + "playtime/playtime-analysis.md"]
for g in guide_files:
    PAGES[g] = f"guides/{Path(g).stem}.html"
guides = []
for g in guide_files:
    text = read(g)
    if g.endswith("playtime-analysis.md"):  # keep the account ID off the site
        text = re.sub(r"\b(20\d\d)-\d\d-\d\d \d\d:\d\d:\d\d", r"\1", text).replace("Last Played (UTC)", "Last Played")
        text = re.sub(r" \(Profile:.*?\)(?=\*)", "", text)
        text = re.sub(r"(?m)^\*Source: Exophase export.*$", "*Source: Exophase export, December 7, 2026.*", text)
    toks = md.parse(text)
    toc, seen, title = [], {}, None
    for i, t in enumerate(toks):
        if t.type == "heading_open":
            raw = toks[i + 1].content
            s = slug(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", raw)); n = seen.get(s, 0); seen[s] = n + 1
            t.attrSet("id", s if not n else f"{s}-{n}")
            if title is None:
                title = no_emoji(plain(raw)); continue
            if t.tag in ("h1", "h2"):
                toc.append((t.tag, t.attrGet("id"), plain(raw)))
                if t.tag == "h1":
                    t.tag = "h2"; t.attrSet("class", "part"); toks[i + 2].tag = "h2"
                else:
                    t.tag = toks[i + 2].tag = "h3"
            elif t.tag in ("h3", "h4", "h5"):
                t.tag = toks[i + 2].tag = f"h{int(t.tag[1]) + 1}"
        if t.type == "inline":
            keep = []
            for ch in t.children:
                if ch.type == "link_open":
                    href = ch.attrGet("href")
                    if not re.match(r"https?:|#", href):
                        path, _, frag = href.partition("#")
                        target = os.path.normpath(os.path.join(os.path.dirname(g), path))
                        to = PAGES.get(target)
                        if to:
                            ch.attrSet("href", "../" + to + (f"#{frag}" if frag and "#" not in to else "")); keep.append(1)
                        else:
                            ch.type = "text"; ch.content = ""; ch.tag = ""; ch.nesting = 0; keep.append(0)
                    else:
                        keep.append(1)
                elif ch.type == "link_close" and not keep.pop():
                    ch.type = "text"; ch.content = ""; ch.tag = ""; ch.nesting = 0
    html = md.renderer.render(toks, md.options, {})
    html = html.replace("<table>", '<div class="scroll" tabindex="0"><table>').replace("</table>", "</table></div>")
    updated = re.search(r"Last updated:\**\s*([A-Z][a-z]+ \d+, \d{4})", text)
    items = "".join(f'<li class="{a}"><a href="#{b}">{e(c)}</a></li>' for a, b, c in toc)
    page(PAGES[g], title, f'<div class="guide"><details class="toc" open><summary>On this page</summary><ul>{items}</ul></details><article class="prose">{html}</article></div>')
    guides.append(dict(src=g, title=title, href=PAGES[g], updated=updated[1] if updated else "", mins=max(1, round(len(text.split()) / 230))))


# Shorter names for guide lists. Each guide's own page keeps its full title.
SHORT = {"resident-evil-narrative-analysis": "Resident Evil: The Bigger Story",
         "capcom-roadmap-2027-2032": "Capcom Predictions, 2027–2032",
         "playtime-analysis": "Full Playtime Analysis"}


def short_title(g):
    return SHORT.get(Path(g["src"]).stem) or re.split(r" [–—] | [(]20", g["title"])[0]


def guide_list(items):
    return '<ul class="guides">' + "".join(
        f'<li><a href="{g["href"]}">{e(short_title(g))}</a><span>{g["mins"]} min read{" · updated " + g["updated"] if g["updated"] else ""}</span></li>' for g in items) + "</ul>"


series = [g for g in guides if "series-guide" in g["src"]]
timelines = [g for g in guides if "timeline" in g["src"]]
industry = [g for g in guides if g["src"].startswith("industry")]
mine = [g for g in guides if g["src"].startswith(P)]
other = [g for g in guides if g not in series + timelines + industry + mine]
page("guides.html", "Guides", "<h1>Guides</h1><p class=lede>Long reads on the series I care about most, how a few big games got made, and what might come next.</p>"
     + "".join(f"<section><h2>{t}</h2>{guide_list(x)}</section>" for t, x in [("Series guides", series), ("How they were made", timelines), ("Rankings and analysis", other), ("Industry outlook", industry), ("About my playtime", mine)]))

# Rankings
short_tier = lambda t: re.sub(r"\s*\(#.*", "", t).partition(" — ")
groups = []
for tier in dict.fromkeys(g["tier"] for g in top150):
    gs = [g for g in top150 if g["tier"] == tier]
    a, _, b = short_tier(tier)
    attrs = [f' data-text="{e(g["game"].lower())}" data-era="{g["era"]}" data-type="{e(g["type"])}" data-decade="{g["year"][:3]}0s"' for g in gs]
    rows = [[g["rank"], e(g["game"]) + (f'<p class="note">{e(notes[g["game"]])}</p>' if notes.get(g["game"]) else ""), g["year"], g["era"], e(g["type"]), e(g["goty"].replace("Pre-2004", "Before 2004")), e(g["hours"])] for g in gs]
    groups.append(f'<section data-group><h2>{e(b)} <small>{a}, {gs[0]["rank"]}–{gs[-1]["rank"]}</small></h2>{table(["#", "Game", "Year", "Era", "Type", "My GOTY", "Hours"], rows, "rank", attrs, (0, 2, 6))}</section>')
decades = sorted({g["year"][:3] + "0s" for g in top150}, reverse=True)
page("top-150.html", "My Top 150", f"""<h1>My Top 150</h1>
<p class=lede>Every era and type of game in one list, with a note on each. Sports series are left out.</p>
<div data-filter><div class="controls">{search("Find a game")}{select("decade", "Decade", decades)}{select("era", "Era", ["Modern", "Legacy"])}<label>Type<select data-key="type" data-part><option value="">All</option><option value="SP">Single-player</option><option value="MP">Multiplayer</option><option value="Co-op">Co-op</option><option value="VR">VR</option></select></label><output aria-live="polite" data-noun="games"></output></div>{"".join(groups)}<p class="none" hidden>No games match. Try a shorter name or set the filters back to All.</p></div>""")

# This or that. Not in the menu: open it at this-or-that.html.
pick_data = json.dumps([[g["game"], g["year"], g["hours"] if re.match(r"~?\d", g["hours"]) else ""] for g in top150], ensure_ascii=False).replace("<", "\\u003c")
card = '<button type="button" class="card"><b></b><span></span></button>'
page("this-or-that.html", "This or that", f"""<h1>This or that</h1>
<p class=lede>Which one do you like more? Tap it, swipe toward it, or use the arrow keys.</p>
<noscript><p>This page needs JavaScript.</p></noscript>
<div id="pick"><div class="arena">{card}<span>or</span>{card}</div>
<p id="pick-done" hidden>There's no new pairing left for this game. Reload the page to get another.</p>
<div class="pick-bar"><button type="button" id="pick-skip">Can't decide</button><button type="button" id="pick-undo">Undo</button><output id="pick-count"></output></div>
<p class="sr" id="pick-say" aria-live="polite"></p><p id="pick-warn" hidden>This browser isn't saving your picks, so they'll be lost when you close the page.</p>
<section><h2>How it matches up</h2><p id="pick-wait"></p>
<div id="pick-out" hidden><p id="pick-early"><b>These are early hints.</b> One pick can move a game several places. The order gets more reliable after 200 to 300 picks.</p><p>Your picks so far against the current Top 150. Games you haven't been asked about can still shift as others pass them.</p>
<div class="movers"><div><h3>Moving up</h3><ol id="pick-up"></ol></div><div><h3>Moving down</h3><ol id="pick-down"></ol></div></div>
<div class="pick-bar"><button type="button" id="pick-copy">Copy results</button><span id="pick-copied" aria-live="polite"></span></div>
<table class="rank pick-table"><thead><tr><th scope="col" class="n">By picks</th><th scope="col">Game</th><th scope="col" class="n">Now</th><th scope="col" class="n">Change</th><th scope="col" class="n">Times asked</th></tr></thead><tbody id="pick-rows"></tbody></table></div>
<p><button type="button" id="pick-reset" hidden>Start over</button></p></section></div>
<script type="application/json" id="pick-data">{pick_data}</script><script defer src="assets/pick.js"></script>""")

# Game of the Year
def entry(x, tag):
    n, name, score, fl = x
    note = "".join(f'<span class="flag">{t}</span>' for k, t in (("⭐", "played later"), ("🌐", "live service")) if k in fl)
    return f'<li><span>{e(name)}{note}</span>{f"<small>{e(score)}</small>" if score else ""}</li>'

years = sorted((y for y in goty if y.isdigit()), reverse=True) + ["before-2004"]
yr = []
for y in years:
    secs = goty[y]
    label = y if y.isdigit() else "Before 2004"
    body = "".join(f'<div><h3>{e(h)}</h3><{t}>{"".join(entry(x, t) for x in xs)}</{t}></div>' for h, xs in secs for t in ["ol" if xs and xs[0][0] else "ul"])
    lead = f'<b>{e(winners[y])}</b><span>{e(", ".join(x[1] for x in secs[0][1][1:3]))}</span>' if y in winners else "<b>Unranked favorites</b>"
    yr.append(f'<details class="year" id="y{y}"><summary><span class="yr">{label}</span><span class="win">{lead}</span></summary><div class="lists">{body}</div></details>')
page("goty.html", "Game of the Year", f'<h1>Game of the Year</h1><p class=lede>My pick for every year since 2004, with the two runners-up. Open a year for the full list.</p><p><button type="button" data-toggle-all>Open all years</button></p>{"".join(yr)}')

# Playtime
plat_rows = [[e(r[0]), e(r[1]), r[2], r[3][:4]] for r in platinums]
page("playtime.html", "Playtime", f"""<h1>Playtime</h1><p class=lede>{total_hours:,.0f} tracked hours across {len(records):,} game records, as of December 7, 2026. Older consoles and some launchers don't report time, so the real total is higher.</p>
<section><h2>Most-played games</h2>{bars(top_games)}</section>
<section><h2>By platform</h2>{bars(platforms)}</section>
<section><h2>By franchise</h2><p>Sports series take the top spots because each yearly release adds up.</p>{bars(franchises)}</section>
<section><h2>Platinum trophies</h2>{table(["Game", "Playtime", "Completion", "Last played"], plat_rows, "plain", None, (1, 2, 3))}</section>
<section id="all"><h2>Every tracked game</h2><p>The same game can appear once per platform. A dash means the service didn't report time.</p>
<div class="controls" id="rec-controls"><label class="grow">Find a game<input type="search" id="rec-q" autocomplete="off"></label><label>Platform<select id="rec-p"><option value="">All</option><option>PlayStation</option><option>Xbox</option><option>Steam</option><option value="Other">Nintendo, mobile and other</option></select></label><label>Sort by<select id="rec-s"><option value="h">Most played</option><option value="d">Last played</option><option value="n">Name</option></select></label><output id="rec-n" aria-live="polite"></output></div>
<div id="rec"></div><button type="button" id="rec-more" hidden>Show 100 more</button></section>
<p><a href="guides/playtime-analysis.html">Read the full playtime analysis</a>, including how the numbers were corrected.</p>""")

# Game log
def log_groups(data, attr=""):
    out = []
    for y, rows in data:
        attrs = [f' data-text="{e(r[1].lower())}" data-platform="{family(r[2])}"' for r in rows]
        cells = [["" if r[0] == "???" else e(r[0].title()), e(r[1]), e(r[2]), e(r[3])] for r in rows]
        out.append(f'<section data-group><h3>{y} <small>{len(rows)} {"game" if len(rows) == 1 else "games"}</small></h3>{table(["Date", "Game", "Platform", "Source"], cells, "log", attrs)}</section>')
    return "".join(out)
n_log, n_wish = sum(len(r) for _, r in log), sum(len(r) for _, r in wish)
fams = ["PlayStation", "Xbox", "Nintendo", "PC and other"]
page("log.html", "Game log", f"""<h1>Game log</h1><p class=lede>{n_log} games bought, claimed or played through a subscription since 2013, and {n_wish} on the way.</p>
<nav class="jump" aria-label="On this page"><a href="#played">Logged</a><a href="#upcoming">Upcoming and wishlist</a></nav>
<div data-filter><div class="controls">{search("Find a game")}{select("platform", "Platform", fams)}<output aria-live="polite" data-noun="games"></output></div>
<h2 id="played">Logged</h2>{log_groups(log[::-1])}<h2 id="upcoming">Upcoming and wishlist</h2>{log_groups(wish)}<p class="none" hidden>No games match. Try a shorter name or set the platform back to All.</p></div>""")

# Collection
def lists(text):
    out, open_ = [], False
    for line in text.split("\n"):
        if m := re.match(r"(#{2,3}) (.+)", line):
            out.append(("</ul>" if open_ else "") + f"<h{len(m[1]) + 1}>{e(no_emoji(m[2]))}</h{len(m[1]) + 1}>"); open_ = False
        elif line.startswith("- "):
            out.append(("" if open_ else "<ul class=items>") + "<li>" + md.renderInline(line[2:].strip()) + "</li>"); open_ = True
    return "".join(out) + ("</ul>" if open_ else "")
page("collection.html", "Collection", f'<h1>Collection</h1><p class=lede>The things on the shelf, and the games good enough to go back to.</p><section class="shelf"><h2>On the shelf</h2>{lists(read(P + "collection.md"))}</section><section class="shelf" id="replays"><h2>Games I went back to</h2>{lists(read(P + "completion/games-beaten-twice.md"))}</section>')

# Home
# PlayStation trophies + Xbox and Steam achievements, from the "Snapshot at a glance" table.
awards = [int(n.replace(",", "")) for n in re.findall(r"^\| (?:PlayStation trophies|Xbox achievements|Steam achievements) earned \| \*\*([\d,]+)\*\*", read(P + "playtime/playtime-analysis.md"), re.M)]
assert len(awards) == 3, "expected PlayStation, Xbox and Steam totals in playtime-analysis.md"
hs = "".join(f'<li><span class="r">{g["rank"]}</span><span class="g">{e(g["game"])}</span><span class="y">{g["year"]}</span><span class="h">{e(g["hours"]) if g["hours"] != "—" else ""}</span></li>' for g in top150[:10])
strip = "".join(f'<li><a href="goty.html#y{y}"><span>{y}</span><b>{e(winners[y])}</b></a></li>' for y in years[:8])
page("index.html", "Alex's Game Archive", f"""<div class="hero"><div><h1>Everything I've played, ranked and logged</h1><p class=lede>My favorite games, every year's winner and where the hours went.</p>
<dl><div><dt>Hours tracked</dt><dd>{total_hours:,.0f}</dd></div><div><dt>Games logged since 2013</dt><dd>{n_log}</dd></div><div><dt>Trophies and achievements</dt><dd>{sum(awards):,}</dd></div></dl></div>
<section class="scores" aria-labelledby="hs"><h2 id="hs">My top ten</h2><ol>{hs}</ol><a href="top-150.html">See all 150</a></section></div>
<section><h2>Game of the Year</h2><ul class="strip">{strip}</ul><p><a href="goty.html">Every year back to 2004</a></p></section>
<section><h2>Where the hours went</h2>{bars(top_games[:6])}<p><a href="playtime.html">All playtime</a></p></section>
<section><h2>Series guides</h2>{guide_list(series)}<p><a href="guides.html">All guides</a></p></section>""", "Alex's game rankings, Game of the Year picks, playtime and franchise guides.")

built = " ".join(p.read_text(encoding="utf8") for p in OUT.rglob("*.html"))
# Last-played dates stay off the site: only the year is shown.
for f in ("records.json", "playtime.html", "guides/playtime-analysis.html"):
    assert not re.search(r"20\d\d-\d\d-\d\d", re.sub(r'(href|id)="[^"]*"', "", (OUT / f).read_text(encoding="utf8"))), f"full date in {f}"
for bad in ["4780390", "playerProfileId", "Cyberzelda"] + [Path(x).stem + ext for x in EXCLUDED for ext in (".md", ".html")]:
    assert bad not in built, f"{bad} leaked into the site"
print(f"Built {len(list(OUT.rglob('*.html')))} pages: {len(top150)} ranked ({sum(bool(notes.get(g["game"])) for g in top150)} with notes), {n_log} logged, {n_wish} upcoming, {len(records)} records")
