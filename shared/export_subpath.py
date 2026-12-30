"""Build country sites to live under a sub-path of another domain.

  python3 shared/export_subpath.py <target_dir> <public_base> <country> [<country> ...]
  e.g. python3 shared/export_subpath.py ../kyrgyzstanguides-static/static/school-calendars \
       https://kyrgyzstanguides.com/school-calendars uk usa

Each site lands in <target_dir>/<country>/ and every root link ("/kent/") gets the
prefix ("/school-calendars/uk/kent/"). The host site keeps its own robots.txt and 404.
"""
import html, json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DROP = ("_headers", "404.html", "robots.txt")
ROOT_LINK = re.compile(r'((?:href|src|action)=")/(?!/)')
JSON_U = re.compile(r'("u":\s*")/(?!/)')


def export(country, target, public_base):
    base_path = "/" + public_base.split("//", 1)[1].split("/", 1)[1].strip("/") + f"/{country}/"
    env = {**os.environ, "SC_BASE_URL": f"{public_base.rstrip('/')}/{country}"}
    subprocess.run([sys.executable, str(HERE / "build.py"), str(ROOT / country)], check=True, env=env)
    out = target / country
    if out.exists(): shutil.rmtree(out)
    shutil.copytree(ROOT / country / "dist", out)
    for name in DROP:
        (out / name).unlink(missing_ok=True)
    form = f"contact-{country}"
    for f in out.rglob("*"):
        if f.suffix not in (".html", ".json", ".js"): continue
        s = f.read_text()
        s = ROOT_LINK.sub(r"\1" + base_path, s)
        s = JSON_U.sub(r"\1" + base_path, s)
        s = s.replace("fetch('/tools/data.json')", f"fetch('{base_path}tools/data.json')")
        s = s.replace('name="contact"', f'name="{form}"').replace('name="form-name" value="contact"', f'name="form-name" value="{form}"')
        f.write_text(s)
    left = [str(f.relative_to(out)) for f in out.rglob("*.html") if re.search(r'(?:href|src|action)="/(?!/|' + re.escape(base_path[1:]) + ')', f.read_text())]
    assert not left, f"{country}: root links left unprefixed in {left[:3]}"
    return json.loads((ROOT / country / "site.json").read_text())


def hub(target, public_base, sites):
    items = "".join(f'<li><a href="{c}/">{html.escape(s["name"])}</a><span>{html.escape(s["tagline"])}</span></li>' for c, s in sites)
    (target / "index.html").write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>School calendars by country</title><meta name="description" content="School term dates and holidays for the UK, Canada, Australia, Germany, the Netherlands, France and US school districts, from official sources.">
<link rel="canonical" href="{public_base.rstrip('/')}/">
<style>body{{font:17px/1.55 system-ui,sans-serif;max-width:44rem;margin:0 auto;padding:3rem 1.25rem;color:#1d2228}}h1{{font-size:2rem;line-height:1.15;margin:0 0 .5rem}}ul{{list-style:none;padding:0;margin:2rem 0}}li{{padding:.9rem 0;border-top:1px solid #d9dde2}}li a{{font-weight:600;font-size:1.15rem;color:#1b4965}}li span{{display:block;color:#5a636d}}a:focus-visible{{outline:2px solid #1b4965;outline-offset:3px}}</style></head>
<body><main><p><a href="/">Kyrgyzstan Guides</a></p><h1>School calendars by country</h1><p>Term dates and school holidays, read from each country's official source. Every page names its source and the day it was checked.</p><ul>{items}</ul></main></body></html>
""")


if __name__ == "__main__":
    target, public_base, countries = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3:]
    assert countries, __doc__
    target.mkdir(parents=True, exist_ok=True)
    sites = [(c, export(c, target, public_base)) for c in countries]
    hub(target, public_base, sites)
    print("exported", ", ".join(countries), "->", target)
