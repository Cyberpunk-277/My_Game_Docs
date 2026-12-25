# /// script
# requires-python = ">=3.11"
# dependencies = ["markdown-it-py==3.0.0"]
# ///
"""Build the website from the Markdown in gaming-history/ into _site/.

Run: uv run website/build.py
Left off the site on purpose: anything in EXCLUDED.
"""
import hashlib, json, os, re, shutil
from html import escape as e
from pathlib import Path
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "gaming-history", ROOT / "_site"
P = "personal/"
SITE = "https://cyberpunk-277.github.io/My_Game_Docs/"
ABOUT = "Alex's game rankings, Game of the Year picks, playtime and franchise guides."
EXCLUDED = {P + "spending/spending-2017.md", P + "spending/spending-2018.md", P + "completion/shaq-game-log.md",
            P + "rankings/game-of-the-generation.md", P + "rankings/top-games-of-the-decade.md", P + "rankings/top-150-by-category.md"}

NAV = [("index.html", "Home"), ("top-150.html", "Top 150"), ("my-taste.html", "My taste"), ("this-or-that.html", "This or that"), ("goty.html", "Game of the Year"),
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


def page(name, title, body, desc="", cls="", card="card.jpg", alt="Alex's Game Archive: everything I've played, ranked and logged"):
    up = "../" * name.count("/")
    section = "guides.html" if name.startswith("guides/") else name
    nav = "".join(f'<a href="{up}{h}"{" aria-current=page" if h == section else ""}>{t}</a>' for h, t in NAV)
    full = title if name == "index.html" else f"{title} – Alex's Game Archive"
    out = OUT / name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(full)}</title><meta name="description" content="{e(desc or ABOUT)}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Alex's Game Archive"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc or ABOUT)}"><meta property="og:url" content="{SITE}{"" if name == "index.html" else name}">
<meta property="og:image" content="{SITE}assets/{card}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="{e(alt)}"><meta name="twitter:card" content="summary_large_image">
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
    for title, xs in sections:                # top games keep my order; honorable mentions go by review score
        if "Honorable" in title:
            xs.sort(key=lambda x: -int((re.search(r"\d+", x[2]) or [0])[0]))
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

# My taste
genre, name = {}, None
for line in read(P + "rankings/genres.md").split("\n"):
    if line.startswith("## "):
        name = line[3:].strip()
    elif line.startswith("- ") and name:
        genre[line[2:].strip()] = name
unsorted = [g["game"] for g in top150 if g["game"] not in genre]
if unsorted:                                  # a new game shouldn't stop the site from publishing
    print("Not in genres.md, so left off My taste:", ", ".join(unsorted))
by_genre = {}
for g in top150:
    if g["game"] in genre:
        by_genre.setdefault(genre[g["game"]], []).append(g)
avg = lambda gs: sum(g["rank"] for g in gs) / len(gs)
ranked_genres = sorted(by_genre.items(), key=lambda x: avg(x[1]))
biggest = max(by_genre.items(), key=lambda x: len(x[1]))
count = lambda n, word="game": f"{n} {word}{'' if n == 1 else 's'}"


low_first = lambda t: t if t[1:2].isupper() else t[:1].lower() + t[1:]


def genre_row(name, gs):
    ticks = "".join(f'<i style="left:{(g["rank"] - 1) / 149 * 100:.1f}%"></i>' for g in gs)
    tops = "".join(f'<li><b>#{g["rank"]}</b> {e(g["game"])}</li>' for g in gs[:5])
    return (f'<li><h3>{e(name)}</h3><p>{count(len(gs))}, average rank {avg(gs):.0f}, {sum(g["rank"] <= 50 for g in gs) or "none"} in my top 50</p>'
            f'<div class="spread" aria-hidden="true">{ticks}</div><ol>{tops}</ol></li>')


def series_row(name, gs):
    games = ", ".join(f'#{g["rank"]} {g["game"]}' for g in gs)
    return f"<li><b>{count(len(gs))}</b><span><strong>{e(name)}</strong><br>{e(games)}</span></li>"


def era(label, lo, hi):
    gs = [g for g in top150 if lo <= int(g["year"]) <= hi and g["game"] in genre]
    n = {}
    for g in gs:
        n[genre[g["game"]]] = n.get(genre[g["game"]], 0) + 1
    tops = sorted(n.items(), key=lambda x: (-x[1], avg(by_genre[x[0]])))[:4]
    return f'<li><h3>{label}</h3><p>{count(len(gs))}</p><ol>' + "".join(f"<li><b>{e(k)}</b><span>{count(v)}</span></li>" for k, v in tops) + "</ol></li>"


SERIES = {"Grand Theft Auto": "Grand Theft Auto", "Halo": "Halo", "The Legend of Zelda": "The Legend of Zelda", "Resident Evil": "Resident Evil", "Final Fantasy": "Final Fantasy",
          "Uncharted": "Uncharted", "Yakuza and Like a Dragon": "Yakuza|Like a Dragon", "Star Wars": "Star Wars", "Mario": r"(Super )?Mario\b", "Assassin's Creed": "Assassin's Creed", "Deus Ex": "Deus Ex",
          "Dishonored": "Dishonored", "Mass Effect": "Mass Effect", "God of War": "God of War", "The Last of Us": "The Last of Us", "Gears of War": "Gears of War", "Red Dead Redemption": "Red Dead", "Titanfall and Apex": "Titanfall|Apex",
          "Call of Duty": "Call of Duty", "DOOM": "DOOM", "Spider-Man": "Marvel's Spider-Man", "Horizon": "Horizon", "Death Stranding": "Death Stranding", "Metal Gear Solid": "Metal Gear", "Destiny": "Destiny", "The Division": "Tom Clancy's The Division", "Ghost": "Ghost of"}
in_series = sorted(((k, [g for g in top150 if re.match(v, g["game"])]) for k, v in SERIES.items()), key=lambda x: (-len(x[1]), avg(x[1]) if x[1] else 0))
in_series = [x for x in in_series if len(x[1]) >= 3]

# Review scores come from the yearly lists. The label (such as "2018 #2") says which line to read.
base = lambda s: re.sub(r"[^a-z0-9]", "", re.sub(r"\(.*?\)", "", s).lower())
score, listed = {}, set()
for g in top150:
    m = re.fullmatch(r"(\d{4}|Pre-2004)(?: #(\d+)| HM)?", g["goty"])   # skips labels that point at another version, such as "(P5)"
    lines = [x for _, xs in goty.get("before-2004" if m and m[1] == "Pre-2004" else m[1] if m else "", []) for x in xs]
    hit = next((x for x in lines if (x[0] == m[2] if m[2] else base(x[1]) == base(g["game"]))), None) if m else None
    if hit and (n := re.search(r"\d+", hit[2])):
        score[g["game"]] = int(n[0]); listed.add(hit[1])
scored = [g for g in top150 if g["game"] in score]
mine_at = {g["game"]: i for i, g in enumerate(scored, 1)}
theirs = lambda n: sum(v > n for v in score.values()) + (sum(v == n for v in score.values()) + 1) / 2   # ties share the middle spot
gap = {g: theirs(score[g]) - mine_at[g] for g in score}
rank_of = {g["game"]: g["rank"] for g in top150}
versus = lambda xs: "".join(f"<li><b>{e(g)}</b><span>#{rank_of[g]} for me, {score[g]} from critics</span></li>" for g in xs)
more = sorted(gap, key=lambda g: -gap[g])[:6]
less = sorted(gap, key=lambda g: gap[g])[:6]
SPORTS = re.compile(r"Madden|MVP Baseball|FIFA|NBA|College Hoops")
covered = {base(x) for x in [*rank_of, *listed, "Half-Life 2"]}      # Half-Life 2 is in The Orange Box
raved = [(int(n[0]), x[1], y) for y, secs in goty.items() for h, xs in secs if "Not Played" not in h for x in xs if (n := re.search(r"\d+", x[2]))]
raved = sorted((x for x in raved if x[0] >= 95 and base(x[1]) not in covered and not SPORTS.search(x[1])), key=lambda x: -x[0])

picker_data = json.dumps([[g["game"], g["year"], g["rank"], genre.get(g["game"], ""), notes.get(g["game"], "")] for g in top150], ensure_ascii=False).replace("<", "\\u003c")
picker = f"""<section class="chooser" id="chooser" hidden><h2>Can't decide what to play?</h2>
<div class="pick-bar"><label>Kind of game<select id="chooser-genre"><option value="">Anything</option>{"".join(f"<option>{e(k)}</option>" for k in sorted(by_genre))}</select></label><button type="button" id="chooser-go">Pick a game for me</button></div>
<div id="chooser-out" aria-live="polite"></div></section><script type="application/json" id="chooser-data">{picker_data}</script><script defer src="assets/chooser.js"></script>"""

page("my-taste.html", "My taste", f"""<h1>My taste</h1>
<p class=lede>What my Top 150 says about me. {e(biggest[0])} is my biggest genre with {len(biggest[1])} games, but {e(low_first(ranked_genres[0][0]))} rank highest on average.</p>
{picker}
<section><h2>Every genre, favorite first</h2><p>Sorted by average rank. Each mark on a line is one game: far left is #1, far right is #150.</p><ol class="genres">{"".join(genre_row(*x) for x in ranked_genres)}</ol></section>
<section class="eras"><h2>What I liked from each era</h2><p>Grouped by when the games came out, not when I played them.</p><ol>{era("Before 2010", 0, 2009)}{era("2010s", 2010, 2019)}{era("2020s", 2020, 2100)}</ol></section>
<section><h2>Series that keep showing up</h2><p>Every series with three or more games in my Top 150.</p><ul class="months">{"".join(series_row(*x) for x in in_series)}</ul></section>
<section><h2>Me and the critics</h2><p>Where my order and the review scores disagree the most. Scores are from Metacritic, or OpenCritic for 2024 games.</p>
<div class="movers"><div><h3>I like these more</h3><ol>{versus(more)}</ol></div><div><h3>Critics like these more</h3><ol>{versus(less)}</ol></div></div>
{f"<p>Some big scores didn't make my Top 150 at all: {e('; '.join(f'{n} ({y}), {v}' for v, n, y in raved))}.</p>" if raved else ""}</section>
<p><a href="top-150.html">See all 150</a></p>""", "My favorite genres, the series that keep showing up, and where the critics and I disagree.")

# This or that
pick_data = json.dumps([[g["game"], g["year"]] for g in top150], ensure_ascii=False).replace("<", "\\u003c")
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
# My best years: words from top-years.md, numbers worked out from the lists
intro, *best = re.split(r"^## ", read(P + "rankings/top-years.md").split("\n", 1)[1], flags=re.M)
in150 = {y: [g["rank"] for g in top150 if g["year"] == y] for y in {g["year"] for g in top150}}
top50 = {y: sum(n <= 50 for n in ns) for y, ns in in150.items()}
def best_year(block):
    y, text = block.split("\n", 1); y = y.strip()
    scores = [int(re.search(r"\d+", x[2])[0]) for x in goty[y][0][1][:10]]
    most = lambda d, v: ", more than any other year" if v == max(d.values()) and list(d.values()).count(v) == 1 else ""
    n = len(in150[y]); count = {k: len(v) for k, v in in150.items()}
    facts = [f"<b>{n}</b> games in my Top 150{most(count, n)}", f"<b>{top50[y]}</b> in the top 50{most(top50, top50[y])}", f"<b>{round(sum(scores) / len(scores))}</b> average review score for my top ten"]
    return f'<li><h3><a href="#y{y}">{y}</a></h3><p>{md.renderInline(text.strip())}</p><ul>{"".join(f"<li>{f}</li>" for f in facts)}</ul></li>'
best_html = f'<section class="best"><h2>My best three years</h2><p>{md.renderInline(intro.strip())}</p><ol>{"".join(map(best_year, best))}</ol></section>'
page("goty.html", "Game of the Year", f'<h1>Game of the Year</h1><p class=lede>My pick for every year since 2004, with the two runners-up. Open a year for the full list, or read <a href="2026-in-review.html">2026 in review</a>.</p>{best_html}<h2>Every year</h2><p><button type="button" data-toggle-all>Open all years</button></p>{"".join(yr)}')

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
        cells = [["" if r[0] == "???" else e(r[0].title()), e(r[1]), e(r[2]), e(no_emoji(r[3]))] for r in rows]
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

# 2026 in review
YEAR = "2026"
ten, mentions = goty[YEAR][0][1], goty[YEAR][1][1]
crit = lambda x: int(re.search(r"\d+", x[2])[0])
bought = next(rows for y, rows in log if y == YEAR)
key = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
played = len({key(r[0]) for r in records if r[4] == YEAR})
# Games released in 2026, as named in the playtime export. New this year, so all their hours are from this year.
NEW = {"Crimson Desert": "Crimson Desert", "NBA 2K27": "NBA 2K27", "Grand Theft Auto VI": "Grand Theft Auto VI", "STAR WARS Zero Company": "Star Wars Zero Company",
       "The Legend of Zelda: Ocarina of Time": "Zelda: Ocarina of Time", "Assassin's Creed Black Flag Resynced": "AC: Black Flag Resynced", "LEGO Batman: Legacy of the Dark Knight": "LEGO Batman",
       "Nioh 3": "Nioh 3", "007 First Light": "007 First Light", "Gears of War: E-Day": "Gears of War: E-Day"}
new_hours = sorted(((NEW[r[0]], r[2] / 60) for r in records if r[0] in NEW and r[4] == YEAR and r[2]), key=lambda x: -x[1])
assert len(new_hours) == len(NEW), new_hours
fresh = [g for g in top150 if g["year"] == YEAR]
before = {g: i for i, g in enumerate((ROOT / "website/top-150-2026-12-08.txt").read_text(encoding="utf8").split("\n")[:-1], 1)}
now = {g["game"]: g["rank"] for g in top150}
moves = sorted(((before[g] - n, g) for g, n in now.items() if g in before), key=lambda x: (-x[0], now[x[1]]))
move_list = lambda xs: "".join(f"<li><b>{e(g)}</b><span>#{before[g]} to #{now[g]}</span></li>" for _, g in xs)
joined = [g for g in now if g not in before]
snub = max(crit(x) for x in mentions); snubs = [x[1] for x in mentions if crit(x) == snub]; low = min(ten, key=crit)
months = {}
for r in bought:
    months.setdefault(r[0][:3].title(), []).append(r[1])
FULL = dict(Jan="January", Feb="February", Mar="March", Apr="April", May="May", Jun="June", Jul="July", Aug="August", Sep="September", Oct="October", Nov="November", Dec="December")
join = lambda xs: xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]
page("2026-in-review.html", "2026 in review", f"""<div class="hero"><div><h1>2026 in review</h1><p class=lede>{e(ten[0][1])} took the year, and it's {"also my favorite game of all time" if top150[0]["game"] == ten[0][1] else f"#{now[ten[0][1]]} on my all-time list"}.</p>
<dl><div><dt>Games added to the log</dt><dd>{len(bought)}</dd></div><div><dt>Different games played by December 7</dt><dd>{played}</dd></div><div><dt>2026 games in my Top 150</dt><dd>{len(fresh)}</dd></div></dl></div>
<section class="scores ten" aria-labelledby="ten"><h2 id="ten">My games of the year <small>Metacritic</small></h2><ol>{"".join(f'<li><span class="r">{x[0]}</span><span class="g">{e(x[1])}</span><span class="y">{crit(x)}</span></li>' for x in ten)}</ol></section></div>
<section><h2>Just missed</h2><p>{e(join([x[1] for x in mentions]))}.</p>
<p>The critics and I didn't always agree. {e(join(snubs))} scored {snub}{" each" if len(snubs) > 1 else ""} and missed my top ten, while {e(low[1])} made it to #{low[0]} with a {crit(low)}.</p></section>
<section><h2>New games that took the most time</h2><p>Games released in 2026, with hours tracked up to December 7.</p>{bars(new_hours)}</section>
<section><h2>The year, month by month</h2><ul class="months">{"".join(f"<li><b>{FULL[m]}</b><span>{e(', '.join(g))}</span></li>" for m, g in months.items())}</ul><p><a href="log.html">See the full game log</a></p></section>
<section><h2>2026 games in my Top 150</h2><ul class="months">{"".join(f'<li><b>#{g["rank"]}</b><span>{e(g["game"])}</span></li>' for g in fresh)}</ul></section>
<section><h2>How my Top 150 changed</h2><p>Compared with the first version of the list, from December 8. Most of the movement came from picking between <a href="this-or-that.html">two games at a time</a>.</p>
<div class="movers"><div><h3>Climbed the most</h3><ol>{move_list(moves[:5])}</ol></div><div><h3>Fell the most</h3><ol>{move_list(sorted(moves)[:5])}</ol></div></div>
<p>{len(joined)} games joined the list, led by {e(joined[0])} at #{now[joined[0]]}. <a href="top-150.html">See all 150</a></p></section>""",
     f"{ten[0][1]} took the year. My top ten, the games that ate the most hours, and how my Top 150 changed.", card="card-2026.jpg", alt=f"2026 in review. Game of the Year: {ten[0][1]}")

# Home
# PlayStation trophies + Xbox and Steam achievements, from the "Snapshot at a glance" table.
awards = [int(n.replace(",", "")) for n in re.findall(r"^\| (?:PlayStation trophies|Xbox achievements|Steam achievements) earned \| \*\*([\d,]+)\*\*", read(P + "playtime/playtime-analysis.md"), re.M)]
assert len(awards) == 3, "expected PlayStation, Xbox and Steam totals in playtime-analysis.md"
hs = "".join(f'<li><span class="r">{g["rank"]}</span><span class="g">{e(g["game"])}</span><span class="y">{g["year"]}</span><span class="h">{e(g["hours"]) if g["hours"] != "—" else ""}</span></li>' for g in top150[:10])
strip = "".join(f'<li><a href="goty.html#y{y}"><span>{y}</span><b>{e(winners[y])}</b></a></li>' for y in years[:8])
due = {}
for y, rows in wish:
    for r in rows:
        m, _, d = r[0].title().partition(" ")
        due[r[1]] = f"{FULL[m]} {int(d)}, {y}" if m in FULL and d.isdigit() else y
ahead = re.findall(r"(?m)^\d+\. (.+?)\s*$", read(P + "rankings/most-anticipated.md"))
for g in ahead:
    if g not in due:                          # released, or spelled differently in the log
        print("No release date found for anticipated game:", g)
ahead_html = "".join(f'<li><span class="r">{i}</span><b>{e(g)}</b><span class="d">{due.get(g, "")}</span></li>' for i, g in enumerate(ahead, 1))
page("index.html", "Alex's Game Archive", f"""<div class="hero"><div><h1>Everything I've played, ranked and logged</h1><p class=lede>My favorite games, every year's winner and where the hours went.</p><p><a href="2026-in-review.html">See my 2026 in review</a></p>
<dl><div><dt>Hours tracked</dt><dd>{total_hours:,.0f}</dd></div><div><dt>Games logged since 2013</dt><dd>{n_log}</dd></div><div><dt>Trophies and achievements</dt><dd>{sum(awards):,}</dd></div></dl></div>
<section class="scores" aria-labelledby="hs"><h2 id="hs">My top ten</h2><ol>{hs}</ol><a href="top-150.html">See all 150</a></section></div>
{picker}
<section><h2>Game of the Year</h2><ul class="strip">{strip}</ul><p><a href="goty.html">Every year back to 2004</a></p></section>
<section><h2>My most anticipated games</h2><ol class="ahead">{ahead_html}</ol><p><a href="log.html#upcoming">Everything on the way</a></p></section>
<section><h2>Where the hours went</h2>{bars(top_games[:6])}<p><a href="playtime.html">All playtime</a></p></section>
<section><h2>Series guides</h2>{guide_list(series)}<p><a href="guides.html">All guides</a></p></section>""", ABOUT)

# Style and script links carry a code that changes with the file, so an updated page never loads an old copy.
version = {f.name: hashlib.sha256(f.read_bytes()).hexdigest()[:8] for f in (OUT / "assets").iterdir() if f.suffix in (".css", ".js")}
for f in OUT.rglob("*.html"):
    if f.parent != OUT / "assets":
        f.write_text(re.sub(r'(assets/([\w-]+\.(?:css|js)))"', lambda m: f'{m[1]}?v={version[m[2]]}"', f.read_text(encoding="utf8")), encoding="utf8")

built = " ".join(p.read_text(encoding="utf8") for p in OUT.rglob("*.html"))
# Last-played dates stay off the site: only the year is shown.
for f in ("records.json", "playtime.html", "guides/playtime-analysis.html"):
    assert not re.search(r"20\d\d-\d\d-\d\d", re.sub(r'(href|id)="[^"]*"', "", (OUT / f).read_text(encoding="utf8"))), f"full date in {f}"
for bad in ["4780390", "playerProfileId", "Cyberzelda"] + [Path(x).stem + ext for x in EXCLUDED for ext in (".md", ".html")]:
    assert bad not in built, f"{bad} leaked into the site"
print(f"Built {len(list(OUT.rglob('*.html')))} pages: {len(top150)} ranked ({sum(bool(notes.get(g["game"])) for g in top150)} with notes), {n_log} logged, {n_wish} upcoming, {len(records)} records")
