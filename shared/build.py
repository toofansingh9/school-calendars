#!/usr/bin/env python3
"""Static school-calendar site generator. Usage: python3 build.py <country-dir>
Reads <country>/site.json, <country>/data/<slug>__<year>.json, <country>/pages/*.html,
<country>/static/*; writes <country>/dist/."""
import calendar, html, json, os, re, shutil, sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
SHARED = Path(__file__).resolve().parent
SITE = json.loads((ROOT / "site.json").read_text())
SITE["base_url"] = os.environ.get("SC_BASE_URL") or SITE["base_url"]   # export_subpath.py serves a site under another domain
DIST = ROOT / "dist"
TODAY = date.today()
esc = html.escape

def d(s): return date.fromisoformat(s)
def fmt(s, short=False):
    x = d(s)
    if SITE.get("lang") == "en-US": return x.strftime("%a %b %-d" if short else "%A, %B %-d, %Y")
    return x.strftime("%a %-d %b" if short else "%A %-d %B %Y")
def weekdays(a, b):
    a, b = d(a), d(b); n = 0
    while a <= b:
        n += a.weekday() < 5; a += timedelta(days=1)
    return n
def cap(s): return s[:1].upper() + s[1:]
def slugify(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

# ---------- data ----------
regions = {}   # slug -> {"name","kind","parent","years":{year:rec}}
for f in sorted((ROOT / "data").glob("*.json")):
    rec = json.loads(f.read_text())
    dropped = [h["name"] for h in rec["holidays"] if not h.get("end") or not h.get("start")]
    rec["holidays"] = [h for h in rec["holidays"] if h.get("end") and h.get("start")]
    if dropped: rec["notes"] = (rec.get("notes", "") + f" End date of the {', '.join(dropped).lower()} is not yet published.").strip()
    rec.setdefault("training_days", []); rec.setdefault("notes", "")
    assert "__" in f.stem, f"bad filename {f.name}"
    slug, year = f.stem.split("__", 1)
    assert rec["slug"] == slug and rec["year"] == year, f"{f.name}: slug/year mismatch"
    for t in rec["terms"]:
        assert d(t["start"]) <= d(t["end"]), f"{f.name}: term {t['name']}"
    for h in rec["holidays"]:
        assert d(h["start"]) <= d(h["end"]), f"{f.name}: holiday {h['name']}"
    r = regions.setdefault(slug, {"slug": slug, "name": rec["name"], "kind": rec["kind"],
                                  "parent": rec.get("parent", ""), "years": {}})
    r["years"][year] = rec

def year_span(rec):
    ds = [t["start"] for t in rec["terms"]] + [t["end"] for t in rec["terms"]] + \
         [h["start"] for h in rec["holidays"]] + [h["end"] for h in rec["holidays"]]
    return (min(ds), max(ds)) if ds else (None, None)

def first_last(rec):
    if not rec["terms"]: return None, None
    return min(t["start"] for t in rec["terms"]), max(t["end"] for t in rec["terms"])

def current_year(r):
    """The year whose span contains today, else the latest with data, else latest."""
    ys = sorted(r["years"])
    for y in ys:
        a, b = first_last(r["years"][y])
        if a and d(a) <= TODAY <= d(b): return y
    for y in ys:                       # between years: the one about to start
        a, _ = first_last(r["years"][y])
        if a and d(a) > TODAY: return y
    with_data = [y for y in ys if r["years"][y]["terms"]]
    return (with_data or ys)[-1]

groups = {}  # parent name -> [region]
for r in regions.values():
    if r["parent"]: groups.setdefault(r["parent"], []).append(r)
PLAN_SLUG, PLAN_TITLE = SITE.get("planner_slug", "holiday-planner"), SITE.get("planner_title", "Holiday planner")
group_slugs = {g: slugify(g) + SITE.get("group_slug_suffix", "") for g in groups}
order = SITE.get("group_order") or sorted(groups)
groups = {g: sorted(groups[g], key=lambda r: r["name"]) for g in order if g in groups}
merged = {r["slug"] for r in regions.values() if r["slug"] in group_slugs.values()}  # region that is also a group


def topic_hits(rec, topic):
    kind = topic.get("type", "holiday")
    if kind == "first_day":
        a, _ = first_last(rec); return [{"name": "First day", "start": a, "end": a}] if a else []
    if kind == "last_day":
        _, b = first_last(rec); return [{"name": "Last day", "start": b, "end": b}] if b else []
    if kind == "training":
        return [{"name": t.get("note") or "Training day", "start": t["date"], "end": t["date"]} for t in rec["training_days"]]
    out = []
    pool = rec["holidays"] + [dict(t["half_term"], name=t["name"] + " half term") for t in rec["terms"] if t.get("half_term")]
    seen = set()
    for h in pool:
        key = (h["start"], h["end"])
        if key in seen: continue
        if any(k in h["name"].lower() for k in topic["match"]) and (not topic.get("months") or d(h["start"]).month in topic["months"]):
            out.append(h); seen.add(key)
    return out

# ---------- html bits ----------
V = SITE["vocab"]
def auth(r): return V.get("authority_by_kind", {}).get(r["kind"], V["authority"])
SW = V["dates_word"] if "school" in V["dates_word"] else "school " + V["dates_word"]
def layout(title, desc, path, body, extra_head=""):
    url = SITE["base_url"].rstrip("/") + path
    nav = "".join(f'<a href="{esc(n["href"])}">{esc(n["label"])}</a>' for n in SITE["nav"] + [{"label": "Tools", "href": "/tools/"}])
    return f"""<!doctype html>
<html lang="{SITE['lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(url)}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{esc(url)}"><meta property="og:type" content="website"><meta property="og:site_name" content="{esc(SITE['name'])}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="{SITE['fonts']}" rel="stylesheet">
<link rel="stylesheet" href="/assets/theme.css">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
{extra_head}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="nav container"><a class="wordmark" href="/">{esc(SITE['name'])}</a><nav aria-label="Main">{nav}</nav></header>
<main id="main" class="container">
{body}
</main>
<footer class="foot container">
<div class="foot__mast"><a class="wordmark" href="/">{esc(SITE['name'])}</a><p>{esc(SITE['footer_line'])}</p></div>
<nav class="foot__links" aria-label="Footer">{"".join(f'<a href="{esc(n["href"])}">{esc(n["label"])}</a>' for n in SITE["footer_nav"])}</nav>
<p class="foot__small">Dates come from the official published calendars and are checked against them. Always confirm with your school before booking.</p>
</footer>
</body>
</html>"""

def breadcrumb(items):
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE["base_url"].rstrip("/") + u} for i, (n, u) in enumerate(items)]}
    crumbs = " / ".join(f'<a href="{esc(u)}">{esc(n)}</a>' if i < len(items) - 1 else f"<span>{esc(n)}</span>" for i, (n, u) in enumerate(items))
    return f'<nav class="crumbs" aria-label="Breadcrumb">{crumbs}</nav>', f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'

def table(head, rows, cls=""):
    NUM = ' class="num"'
    th = "".join(f"<th{NUM if h.endswith('*') else ''}>{esc(h.rstrip('*'))}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td{NUM if isinstance(c, tuple) else ''}>{c[0] if isinstance(c, tuple) else c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tablewrap"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'

def month_grid(rec):
    a, b = year_span(rec)
    if not a: return ""
    a, b = d(a).replace(day=1), d(b)
    status = {}
    def mark(s, e, c):
        x, y = d(s), d(e)
        while x <= y: status.setdefault(x, c); x += timedelta(days=1)
    for t in rec["training_days"]: mark(t["date"], t["date"], "train")
    for h in rec["holidays"]: mark(h["start"], h["end"], "break")
    for t in rec["terms"]:
        if t.get("half_term"): mark(t["half_term"]["start"], t["half_term"]["end"], "break")
    for t in rec["terms"]: mark(t["start"], t["end"], "term")
    out = []
    m = a
    while m <= b:
        cal = calendar.Calendar(0).monthdayscalendar(m.year, m.month)
        cells = []
        for week in cal:
            for i, day in enumerate(week):
                if not day: cells.append("<span></span>"); continue
                dt = date(m.year, m.month, day)
                c = "wknd" if i >= 5 else status.get(dt, "out")
                cells.append(f'<span class="{c}">{day}</span>')
        out.append(f'<div class="month"><h3>{m.strftime("%B %Y")}</h3><div class="days"><b>M</b><b>T</b><b>W</b><b>T</b><b>F</b><b>S</b><b>S</b>{"".join(cells)}</div></div>')
        m = (m.replace(day=28) + timedelta(days=4)).replace(day=1)
    legend = f'<p class="legend"><span class="term">School day</span> <span class="break">{esc(cap(V["break"]))}</span> <span class="train">{esc(cap(V["training"]))}</span> <span class="wknd">Weekend</span></p>'
    return f'<section class="grid-sec"><h2>Month by month</h2>{legend}<div class="months">{"".join(out)}</div></section>'

def ics(r, rec):
    ev = []
    def add(uid, s, e, summ):
        e1 = (d(e) + timedelta(days=1)).strftime("%Y%m%d")
        ev.append(f"BEGIN:VEVENT\nUID:{uid}@{SITE['base_url'].split('//')[-1]}\nDTSTAMP:{TODAY.strftime('%Y%m%d')}T000000Z\nDTSTART;VALUE=DATE:{d(s).strftime('%Y%m%d')}\nDTEND;VALUE=DATE:{e1}\nSUMMARY:{summ}\nEND:VEVENT")
    for i, t in enumerate(rec["terms"]):
        add(f"{r['slug']}-{rec['year']}-t{i}s", t["start"], t["start"], f"{t['name']} starts: {r['name']}")
        add(f"{r['slug']}-{rec['year']}-t{i}e", t["end"], t["end"], f"{t['name']} ends: {r['name']}")
        if t.get("half_term"): add(f"{r['slug']}-{rec['year']}-t{i}h", t["half_term"]["start"], t["half_term"]["end"], f"{t['name']} half term: {r['name']}")
    for i, h in enumerate(rec["holidays"]): add(f"{r['slug']}-{rec['year']}-h{i}", h["start"], h["end"], f"{h['name']}: {r['name']}")
    for i, t in enumerate(rec["training_days"]): add(f"{r['slug']}-{rec['year']}-d{i}", t["date"], t["date"], f"{cap(V['training'])}: {r['name']}")
    return "BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//" + SITE["name"] + "//EN\nCALSCALE:GREGORIAN\n" + "\n".join(ev) + "\nEND:VCALENDAR\n"

def status_note(rec, r):
    if rec["status"] == "tentative":
        return f'<p class="note note--warn">The {esc(auth(r))} marks these dates as provisional. They can still change.</p>'
    if rec["status"] == "missing":
        return f'<p class="note note--warn">The {esc(auth(r))} has not published official dates for {esc(rec["year"])} yet. The source below is where they will appear.</p>'
    return ""

def region_body(r, rec, as_group=False):
    years = sorted(r["years"])
    CUR = ' aria-current="page"'
    yr_nav = " ".join(f'<a href="/{r["slug"]}/{"" if y == current_year(r) else y + "/"}"{CUR if y == rec["year"] else ""}>{esc(y)}</a>' for y in years)
    a, b = first_last(rec)
    n_train = len(rec["training_days"])
    cards = ""
    if a:
        longest = max(rec["holidays"], key=lambda h: weekdays(h["start"], h["end"]), default=None)
        cards = f"""<div class="cards">
<div class="card"><p>First day</p><strong>{fmt(a, True)}</strong><span>{d(a).year}</span></div>
<div class="card"><p>Last day</p><strong>{fmt(b, True)}</strong><span>{d(b).year}</span></div>
<div class="card"><p>Longest {esc(V['break'])}</p><strong>{esc(longest['name']) if longest else '–'}</strong><span>{weekdays(longest['start'], longest['end']) if longest else 0} weekdays</span></div>
<div class="card"><p>{esc(cap(V['training']))}s listed</p><strong class="num">{n_train}</strong><span>{'as published' if n_train else 'set by ' + V.get('sets_training', 'schools')}</span></div>
</div>"""
    has_ht = any(t.get("half_term") for t in rec["terms"])
    terms_t = table(["Term", "Starts", "Ends"] + (["Half term"] if has_ht else []) + ["Weekdays*"],
        [[esc(t["name"]), fmt(t["start"]), fmt(t["end"])] +
         ([(fmt(t["half_term"]["start"], True) + " to " + fmt(t["half_term"]["end"], True)) if t.get("half_term") else "–"] if has_ht else []) +
         [(str(weekdays(t["start"], t["end"]) - (weekdays(t["half_term"]["start"], t["half_term"]["end"]) if t.get("half_term") else 0)),)] for t in rec["terms"]]) if rec["terms"] else ""
    hols_t = table([cap(V["break"]), "From", "To", "Weekdays off*"],
        [[esc(h["name"]), fmt(h["start"]), fmt(h["end"]), (str(weekdays(h["start"], h["end"])),)] for h in rec["holidays"]]) if rec["holidays"] else ""
    train_t = table([cap(V["training"]), "Note"], [[fmt(t["date"]), esc(t.get("note", ""))] for t in rec["training_days"]]) if rec["training_days"] else f'<p>No {esc(V["training"])}s are listed by the {esc(auth(r))}. They are set by {esc(V.get("sets_training", "schools"))}.</p>'
    neighbours = ""
    if r["parent"] and not as_group:
        sib = [x for x in groups.get(r["parent"], []) if x["slug"] != r["slug"]][:12]
        neighbours = f'<section><h2>Other {esc(V["region_plural"])} in {esc(r["parent"])}</h2><p class="links">' + " ".join(f'<a href="/{x["slug"]}/">{esc(x["name"])}</a>' for x in sib) + f' <a href="/{group_slugs[r["parent"]]}/">See all {esc(r["parent"])}</a></p></section>'
    heading = "h1"
    return f"""<header class="page-head">
<{heading}>{esc(r['name'])} {esc(V['dates_word'])} {esc(rec['year'])}</{heading}>
<p class="lead">{esc(cap(V['year_label']))} {esc(rec['year'])} for schools in {esc(r['name'])}, from the {esc(auth(r))}’s own calendar.</p>
</header>
<p class="yearnav">Year: {yr_nav}. <a href="/{r['slug']}/{rec['year']}.ics">Add to calendar (.ics)</a></p>
{status_note(rec, r)}
{cards}
<section><h2>Terms</h2>{terms_t}</section>
<section><h2>{esc(cap(V['break']))}s</h2>{hols_t}</section>
<section><h2>{esc(cap(V['training']))}s</h2>{train_t}</section>
{month_grid(rec)}
<section class="well"><h2>Plan around these dates</h2><p class="links"><a href="/childcare-days/?r={r['slug']}">Childcare days to cover</a> <a href="/{PLAN_SLUG}/?r={r['slug']}">When can we go away?</a> <a href="/compare/?r={r['slug']}">Compare with another {esc(V['region_singular'])}</a></p></section>
<section class="source"><h2>Source</h2><p>{esc(rec.get('notes','').replace('–', ' to ').replace(' - ', ' to '))}</p><p>Dates taken from <a href="{esc(rec['source_url'])}" rel="noopener">{esc((rec.get('source_title') or rec['source_url']).replace(' – ', ': ').replace('–', ' to '))}</a>, checked {fmt(rec['checked'])}. Weekday counts are ours and do not subtract public holidays.</p></section>
{neighbours}"""

# ---------- write ----------
if DIST.exists(): shutil.rmtree(DIST)
(DIST / "assets").mkdir(parents=True)
for f in (ROOT / "static").glob("*"): shutil.copy(f, DIST / "assets" / f.name)
shutil.copy(SHARED / "site.css", DIST / "assets" / "site.css")
shutil.copy(SHARED / "tools.js", DIST / "assets" / "tools.js")
(DIST / "favicon.svg").write_text(SITE["favicon_svg"])
urls = []
def write(path, html_text):
    p = DIST / path.strip("/") / "index.html" if not path.endswith(".html") else DIST / path.strip("/")
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text(html_text)
    if not path.endswith(".html"): urls.append(path)

# region pages (+ ics)
for r in regions.values():
    cur = current_year(r)
    for y, rec in r["years"].items():
        path = f"/{r['slug']}/" if y == cur else f"/{r['slug']}/{y}/"
        (DIST / r["slug"]).mkdir(parents=True, exist_ok=True)
        (DIST / r["slug"] / f"{y}.ics").write_text(ics(r, rec))
        if y == cur: (DIST / f"{r['slug']}.ics").write_text(ics(r, rec))   # short link: /<slug>.ics = current year
        if r["slug"] in merged and y == cur: continue   # rendered with the group page
        crumbs, ld = breadcrumb([("Home", "/")] + ([(r["parent"], f"/{group_slugs[r['parent']]}/")] if r["parent"] else []) + [(r["name"], f"/{r['slug']}/")])
        title = f"{r['name']} {V['dates_word']} {y}"
        a, b = first_last(rec)
        desc = f"{r['name']} {SW} {y}: first day {fmt(a, True)}, last day {fmt(b, True)}, every {V['break']} with dates, from the {auth(r)}." if a else f"{r['name']} {SW} {y}, from the {auth(r)}."
        write(path, layout(f"{title} · {SITE['name']}", desc, path, crumbs + region_body(r, rec), ld))

# group pages
for g, rs in groups.items():
    gs = group_slugs[g]; path = f"/{gs}/"
    rows = []
    for r in rs:
        if r["slug"] == gs: continue
        rec = r["years"][current_year(r)]; a, b = first_last(rec)
        cols = [f'<a href="/{r["slug"]}/">{esc(r["name"])}</a>', fmt(a, True) if a else "–", fmt(b, True) if b else "–"]
        for t in SITE["group_columns"]:
            topic = next(x for x in SITE["topics"] if x["slug"] == t)
            hits = topic_hits(rec, topic)
            cols.append((fmt(hits[0]["start"], True) + (" to " + fmt(hits[0]["end"], True) if hits[0]["end"] != hits[0]["start"] else "")) if hits else "–")
        rows.append(cols)
    head = [cap(V["region_singular"]), "First day", "Last day"] + [next(x for x in SITE["topics"] if x["slug"] == t)["title"] for t in SITE["group_columns"]]
    own = ""
    if gs in regions:
        r = regions[gs]; own = region_body(r, r["years"][current_year(r)], as_group=True)
        h1 = ""
    else:
        h1 = f"<h1>{esc(g)} {esc(SW)}</h1><p class=\"lead\">{len(rows)} {esc(V['region_plural'])} in {esc(g)}, each with its own page, dates from the {esc(V['authority'])}.</p>"
    crumbs, ld = breadcrumb([("Home", "/"), (g, path)])
    body = crumbs + (f'<header class="page-head">{h1}</header>' if h1 else "") + own + f'<section><h2>{esc(cap(V["region_plural"]))} in {esc(g)}</h2>{table(head, rows, "wide")}</section>'
    write(path, layout(f"{g} {SW} · {SITE['name']}", f"{cap(SW)} for every {V['region_singular']} in {g}: first and last day, {V['break']}s and {V['training']}s.", path, body, ld))

# topic pages
all_years = sorted({y for r in regions.values() for y in r["years"]})
from collections import Counter
site_cur = Counter(current_year(r) for r in regions.values()).most_common(1)[0][0]
for topic in SITE["topics"]:
    for y in all_years:
        rows = []
        for r in sorted(regions.values(), key=lambda r: (r["parent"], r["name"])):
            rec = r["years"].get(y)
            if not rec: continue
            for h in topic_hits(rec, topic):
                rows.append((h["start"], [f'<a href="/{r["slug"]}/{"" if y == current_year(r) else y + "/"}">{esc(r["name"])}</a>', esc(r["parent"]) if r["parent"] else esc(r["kind"].replace("-", " ")), fmt(h["start"]), fmt(h["end"]) if h["end"] != h["start"] else "–", (str(weekdays(h["start"], h["end"])),)]))
        if not rows: continue
        rows.sort(key=lambda x: x[0])
        is_cur = y == site_cur
        path = f"/{topic['slug']}/" if is_cur else f"/{topic['slug']}/{y}/"
        yr_nav = " ".join(f'<a href="/{topic["slug"]}/{"" if yy == site_cur else (yy + "/")}">{yy}</a>' if yy != y else f"<span>{yy}</span>" for yy in all_years)
        crumbs, ld = breadcrumb([("Home", "/"), (topic["title"], path)])
        body = f"""{crumbs}<header class="page-head"><h1>{esc(topic['title'])} {esc(y)}</h1><p class="lead">{esc(topic['lead'])}</p></header><p class="yearnav">Year: {yr_nav}</p>
<section>{table([cap(V['region_singular']), cap(V['group_singular']) if V.get('group_singular') else 'Type', 'From', 'To', 'Weekdays*'], [r for _, r in rows], 'wide')}</section>"""
        write(path, layout(f"{topic['title']} {y} · {SITE['name']}", f"{topic['title']} {y} for every {V['region_singular']}: dates and weekdays off, from each {V['authority']}.", path, body, ld))

# tools: one data file + three client-side tool pages
def off_list(rec):
    o = [[h["start"], h["end"], h["name"]] for h in rec["holidays"]]
    o += [[t["half_term"]["start"], t["half_term"]["end"], t["name"] + " half term"] for t in rec["terms"] if t.get("half_term")]
    o += [[t["date"], t["date"], cap(V["training"]) + (": " + t["note"] if t.get("note") and t["note"].lower() != V["training"].lower() else "")] for t in rec["training_days"]]
    return sorted(o)
tool_data = {"years": all_years, "cur": site_cur, "regions": [
    {"s": r["slug"], "n": r["name"], "g": r["parent"], "u": f"/{r['slug']}/", "cur": current_year(r),
     "y": {y: dict(zip(("f", "l"), first_last(rec)), off=off_list(rec)) for y, rec in r["years"].items()}}
    for r in sorted(regions.values(), key=lambda r: (order.index(r["parent"]) if r["parent"] in order else len(order), r["name"]))]}
(DIST / "tools").mkdir(parents=True, exist_ok=True)
(DIST / "tools" / "data.json").write_text(json.dumps(tool_data, ensure_ascii=False, separators=(",", ":")))
RS, RP = V["region_singular"], V["region_plural"]
TOOLS = [
    ("childcare-days", "childcare", "Childcare days", "How many school days off do you need to cover?",
     f"Pick your {RS} to count every weekday the schools are closed during the {V['year_label']}: one-off days, longer {V['break']}s and the longest stretch."),
    ("compare", "compare", f"Compare two {RP}", "Two schools, one family",
     f"Children at schools in different {RP}? See the weekdays one is off and the other is not, and the days both are off."),
    (PLAN_SLUG, "planner", PLAN_TITLE, "When can we actually go away?",
     f"Pick your {RS} to see every stretch of four days or more with no school missed, and short trips that cost only one or two school days."),
]
words = json.dumps({k: V[k] for k in ("region_singular", "region_plural", "year_label", "authority", "dates_word", "break")})
for slug, kind, title, h1, lead in TOOLS:
    path = f"/{slug}/"
    crumbs, ld = breadcrumb([("Home", "/"), ("Tools", "/tools/"), (title, path)])
    body = f"""{crumbs}<header class="page-head"><h1>{esc(h1)}</h1><p class="lead">{esc(lead)}</p></header>
<div data-tool="{kind}" data-words="{esc(words)}"><form id="pick" class="pick" onsubmit="return false"><p>Loading…</p></form><div id="out" aria-live="polite"></div></div>
<noscript><p class="note">This tool needs JavaScript. Every {esc(RS)} page lists the same dates as tables.</p></noscript>
<script src="/assets/tools.js" defer></script>"""
    write(path, layout(f"{title} · {SITE['name']}", lead, path, body, ld))
crumbs, ld = breadcrumb([("Home", "/"), ("Tools", "/tools/")])
cards_html = "".join(f'<div class="browse"><h3><a href="/{s}/">{esc(t)}</a></h3><p>{esc(l)}</p></div>' for s, _, t, _, l in TOOLS)
write("/tools/", layout(f"Planning tools · {SITE['name']}", f"Free tools built on the {SW} of every {RS}: childcare days, comparing two {RP}, and a holiday planner.", "/tools/",
      f'{crumbs}<header class="page-head"><h1>Planning tools</h1><p class="lead">Built on the same official dates as the rest of the site.</p></header>{cards_html}', ld))

# static pages
for f in sorted((ROOT / "pages").glob("*.html")):
    raw = f.read_text(); m = re.match(r"<!--meta (.*?)-->", raw, re.S); meta = json.loads(m.group(1)); body = raw[m.end():]
    path = f"/{f.stem}/"
    crumbs, ld = breadcrumb([("Home", "/"), (meta["title"], path)])
    write(path, layout(f"{meta['title']} · {SITE['name']}", meta["description"], path, f'{crumbs}<header class="page-head"><h1>{esc(meta["title"])}</h1></header><div class="prose">{body}</div>', ld))

# home
search = [{"n": r["name"], "u": f"/{r['slug']}/", "g": r["parent"]} for r in regions.values()]
browse = ""
if groups:
    for g, rs in groups.items():
        browse += f'<div class="browse"><h3><a href="/{group_slugs[g]}/">{esc(g)}</a></h3><p class="links">' + " ".join(f'<a href="/{r["slug"]}/">{esc(r["name"])}</a>' for r in rs if r["slug"] != group_slugs[g]) + "</p></div>"
else:
    browse = '<p class="links">' + " ".join(f'<a href="/{r["slug"]}/">{esc(r["name"])}</a>' for r in sorted(regions.values(), key=lambda r: r["name"])) + "</p>"
topics_html = " ".join(f'<a href="/{t["slug"]}/">{esc(t["title"])}</a>' for t in SITE["topics"])
n = len(regions)
home = f"""<section class="hero">
<h1>{esc(SITE['hero_h1'])}</h1>
<p class="lead">{esc(SITE['hero_line'])}</p>
<form class="search" role="search" action="/" onsubmit="return false"><label for="q">Find your {esc(V['region_singular'])}</label><input id="q" type="search" placeholder="e.g. {esc(SITE['search_example'])}" autocomplete="off"><ul id="hits" class="hits" hidden></ul></form>
</section>
<section><h2>Browse by {esc(V['group_singular']) if V.get('group_singular') else V['region_singular']}</h2>{browse}</section>
<section><h2>Across every {esc(V['region_singular'])}</h2><p class="links">{topics_html}</p></section>
<section><h2>Plan around the dates</h2><p class="links"><a href="/childcare-days/">Childcare days</a> <a href="/compare/">Compare two {esc(V['region_plural'])}</a> <a href="/{PLAN_SLUG}/">{PLAN_TITLE}</a></p></section>
<section class="well"><h2>How we check</h2><p>{esc(SITE['check_line'])} <a href="/how-we-check/">Read how we check</a></p></section>
<script id="idx" type="application/json">{json.dumps(search, ensure_ascii=False)}</script>
<script>
(function(){{var q=document.getElementById('q'),h=document.getElementById('hits'),idx=JSON.parse(document.getElementById('idx').textContent);
q.addEventListener('input',function(){{var v=q.value.trim().toLowerCase();h.innerHTML='';if(v.length<2){{h.hidden=true;return;}}
var m=idx.filter(function(x){{return x.n.toLowerCase().indexOf(v)>-1||(x.g||'').toLowerCase().indexOf(v)>-1}}).slice(0,8);
m.forEach(function(x){{var li=document.createElement('li'),a=document.createElement('a');a.href=x.u;a.textContent=x.n+(x.g?', '+x.g:'');li.appendChild(a);h.appendChild(li)}});h.hidden=!m.length;}});}})();
</script>"""
ld_home = f'<script type="application/ld+json">{json.dumps({"@context":"https://schema.org","@type":"WebSite","name":SITE["name"],"url":SITE["base_url"],"description":SITE["description"]})}</script>'
write("/", layout(f"{SITE['name']} · {SITE['tagline']}", SITE["description"], "/", home, ld_home))

# 404, sitemap, robots, headers
(DIST / "404.html").write_text(layout(f"Page not found · {SITE['name']}", "Page not found.", "/404.html", '<header class="page-head"><h1>Page not found</h1><p class="lead">The page may have moved. Start from the <a href="/">home page</a>.</p></header><meta name="robots" content="noindex">'))
base = SITE["base_url"].rstrip("/")
(DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{esc(base + u)}</loc><lastmod>{TODAY}</lastmod></url>\n" for u in urls) + "</urlset>\n")
(DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
(DIST / "_headers").write_text("/*\n  X-Content-Type-Options: nosniff\n  X-Frame-Options: DENY\n  Referrer-Policy: strict-origin-when-cross-origin\n  Permissions-Policy: camera=(), microphone=(), geolocation=()\n/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n")
print(f"{SITE['name']}: {len(regions)} regions, {sum(len(r['years']) for r in regions.values())} region-years, {len(urls)} pages")
