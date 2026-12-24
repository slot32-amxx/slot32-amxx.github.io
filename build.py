"""Builds the catalog into dist/ from the README and the releases of every plugin in plugins.json."""
import argparse
import html
import json
import os
import re
import shutil
import urllib.request
from datetime import datetime
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
OWNER = "slot32-amxx"
SITE = "https://slot32-amxx.github.io"
INCLUDE = f"{OWNER}/slot32-inc"
# The languages AMX Mod X ships with
LANGUAGES = "en de sr tr fr sv da pl nl es bp cz fi bg ro hu lt sk mk hr bs ru cn al pt".split()
# Sections of the README that go to the page of the plugin, in this order
SECTIONS = ["Features", "Requirements", "Installation", "Commands", "Configuration", "Shared settings", "For developers"]


def request(url, data=None, raw=False):
    headers = {"User-Agent": "slot32-site", "Accept": "application/vnd.github.raw+json" if raw else "application/vnd.github+json"}
    # Only the API gets the token, never the servers with pictures
    if os.environ.get("GITHUB_TOKEN") and url.startswith("https://api.github.com/"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    body = json.dumps(data).encode() if data is not None else None
    with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=30) as response:
        return response.read()


def render(text, repo, tag):
    """Markdown to HTML by GitHub itself, so it looks the same as in the repository and is already sanitized."""
    if not text.strip():
        return ""
    result = request("https://api.github.com/markdown", {"text": text, "mode": "gfm", "context": repo}).decode()
    result = re.sub(r'<div class="markdown-heading"[^>]*>(<h\d)[^>]*>(.*?)(</h\d>).*?</div>', r"\1>\2\3", result, flags=re.S)
    # Relative links lead to the files of the released version
    return re.sub(r'href="(?!https?:|#|mailto:)([^"]+)"', rf'href="https://github.com/{repo}/blob/{tag}/\1"', result)


def section(readme, title):
    match = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", readme, re.S | re.M)
    return match[1].strip() if match else ""


def load(name):
    repo = name if "/" in name else f"{OWNER}/{name}"
    api = f"https://api.github.com/repos/{repo}"
    releases = [r for r in json.loads(request(f"{api}/releases?per_page=100")) if not r["draft"] and not r["prerelease"]]
    if not releases:
        raise SystemExit(f"{repo} has no releases")
    tag = releases[0]["tag_name"]
    readme = request(f"{api}/contents/README.md?ref={tag}", raw=True).decode().replace("\r\n", "\n")

    # The title may contain a suffix in old versions, the name of the file is always right
    title = re.search(r"^# (.+)$", readme, re.M)[1].removesuffix("-ReAPI")
    summary = next(line for line in readme.split("\n")[1:] if line and not line.startswith(("[!", "#")))
    # The whole site is about Counter-Strike plugins, the page does not have to repeat it
    summary = re.sub(r"^AMX Mod X plugin for Counter-Strike 1\.6 that (\w)", lambda m: m[1].upper(), summary)
    # It is shown as plain text
    summary = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", summary)
    slug = title.lower()

    # The badge in the README of the plugin reads this file. It is about the main branch, where translators work
    lang = request(f"{api}/contents/addons/amxmodx/data/lang/{name.split('/')[-1].replace('-', '_')}.txt", raw=True).decode()
    percent = translated(lang)
    (DIST / slug).mkdir(parents=True, exist_ok=True)
    badge = {"schemaVersion": 1, "label": "translations", "message": f"{percent}%", "color": "brightgreen" if percent == 100 else "yellow"}
    (DIST / slug / "translations.json").write_text(json.dumps(badge), "utf-8")

    pictures = []
    for alt, path in re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", section(readme, "Screenshots")):
        file = DIST / slug / Path(path).name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(request(f"{api}/contents/{path}?ref={tag}", raw=True))
        pictures.append((alt, file.name))

    versions = []
    for release in releases:
        archive = next((a for a in release["assets"] if a["name"].endswith(".zip")), None)
        versions.append({
            "number": release["tag_name"].removeprefix("v"),
            "date": datetime.fromisoformat(release["published_at"]),
            "notes": render((release["body"] or "").replace("\r\n", "\n"), repo, release["tag_name"]),
            "url": release["html_url"],
            "archive": archive,
        })
    sections = [(s, render(section(readme, s), repo, tag)) for s in SECTIONS]
    return {"title": title, "slug": slug, "summary": summary, "repo": repo, "pictures": pictures, "versions": versions,
            "sections": [(s, text) for s, text in sections if text]}


def translated(text):
    """Percentage of translated messages, counted as in tests/check_lang.py of the plugins."""
    languages, current = {}, None
    for line in text.splitlines():
        if match := re.fullmatch(r"\[(\w\w)\]", line.strip()):
            current = languages.setdefault(match[1], set())
        elif current is not None and (match := re.match(r"(\w+) = .", line)):
            current.add(match[1])
    codes = {*LANGUAGES, *languages}
    done = sum(len(languages.get(code, set()) & languages["en"]) for code in codes)
    return done * 100 // (len(codes) * len(languages["en"]))


def day(date):
    return f'<time datetime="{date:%Y-%m-%d}">{date.day} {date:%B %Y}</time>'


def download(version, css="button"):
    if not version["archive"]:
        return f'<a class="{css}" href="{version["url"]}">View on GitHub</a>'
    size = max(1, round(version["archive"]["size"] / 1024))
    return f'<a class="{css}" href="{version["archive"]["browser_download_url"]}">Download {version["number"]}</a> <span class="dim">{size} KB, zip</span>'


def page(path, title, description, content, depth):
    template = Template((ROOT / "page.html").read_text("utf-8"))
    file = DIST / path / "index.html" if not path.endswith(".html") else DIST / path
    file.parent.mkdir(parents=True, exist_ok=True)
    url = f"{SITE}/{path}/" if path and not path.endswith(".html") else f"{SITE}/{path}"
    file.write_text(template.substitute(title=html.escape(title), description=html.escape(description), content=content, root="../" * depth, url=url), "utf-8")


def plugin_page(p):
    latest = p["versions"][0]
    e = html.escape
    pictures = "".join(f'<a href="{e(f)}"><img src="{e(f)}" alt="{e(alt)}" loading="lazy"><span>{e(alt)}</span></a>' for alt, f in p["pictures"])
    sections = "".join(f'<section id="{s.lower().replace(" ", "-")}"><h2>{e(s)}</h2>{text}</section>' for s, text in p["sections"])
    history = ""
    for v in p["versions"]:
        get = download(v, "link") if v["archive"] else f'<a class="link" href="{v["url"]}">View on GitHub</a>'
        history += f'<article class="version"><header><h3>{e(v["number"])}</h3>{day(v["date"])}<span class="get">{get}</span></header>{v["notes"]}</article>'
    return f'''
<p class="crumb"><a href="../">All plugins</a></p>
<div class="intro">
<h1><i>[</i>{e(p["title"])}<i>]</i></h1>
<p class="lead">{e(p["summary"])}</p>
<p class="actions">{download(latest)}<a class="link" href="https://github.com/{p["repo"]}">Source code</a><a class="link" href="https://github.com/{p["repo"]}/issues">Report a bug</a></p>
</div>
{f'<div class="shots">{pictures}</div>' if pictures else ""}
{sections}
<section id="history"><h2>Version history</h2>{history}</section>'''


def home_page(plugins):
    e = html.escape
    rows = "".join(f'''<tr>
<td class="name"><a href="{p["slug"]}/">{e(p["title"])}</a><p>{e(p["summary"])}</p></td>
<td class="num">{e(p["versions"][0]["number"])}</td>
<td class="date">{day(p["versions"][0]["date"])}</td>
<td class="get">{download(p["versions"][0]).split(" <span")[0]}</td>
</tr>''' for p in plugins)
    return f'''
<div class="intro home">
<h1>Plugins for Counter&#8209;Strike 1.6 servers</h1>
<p class="lead">Slot32 is a set of open-source AMX Mod X plugins. They need AMX Mod X 1.9 or 1.10, ReHLDS and ReGameDLL_CS, some also need ReAPI. Each one is installed separately.</p>
</div>
<section>
<table class="list"><thead><tr><th>Plugin</th><th>Version</th><th>Released</th><th><span class="hidden">Download</span></th></tr></thead><tbody>{rows}</tbody></table>
</section>'''


def settings_page():
    """The settings are described only in the README of the shared include, plugins link to this page."""
    api = f"https://api.github.com/repos/{INCLUDE}"
    tag = json.loads(request(f"{api}/releases/latest"))["tag_name"]
    text = section(request(f"{api}/contents/README.md?ref={tag}", raw=True).decode().replace("\r\n", "\n"), "Shared settings")
    if not text:
        raise SystemExit(f"{INCLUDE} does not describe the shared settings")
    return f'''
<div class="intro">
<h1>Shared settings</h1>
<p class="lead">Settings that all Slot32 plugins on a server have in common.</p>
</div>
<section>{render(text, INCLUDE, tag)}</section>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugins", nargs="+", help="repositories to use instead of plugins.json")
    names = parser.parse_args().plugins or json.loads((ROOT / "plugins.json").read_text("utf-8"))

    shutil.rmtree(DIST, ignore_errors=True)
    shutil.copytree(ROOT / "static", DIST)
    plugins = sorted((load(name) for name in names), key=lambda p: p["versions"][0]["date"], reverse=True)

    page("", "Slot32: plugins for Counter-Strike 1.6 servers", "Open-source AMX Mod X plugins for Counter-Strike 1.6 servers.", home_page(plugins), 0)
    for p in plugins:
        page(p["slug"], f'{p["title"]}: plugin for Counter-Strike 1.6', p["summary"], plugin_page(p), 1)
    page("settings", "Shared settings of the Slot32 plugins", "Settings in slot32.ini that all Slot32 plugins on a server have in common.", settings_page(), 1)
    page("404.html", "Page not found", "There is no such page.", '<div class="intro"><h1>There is no such page</h1><p class="lead"><a href="/">See all plugins</a></p></div>', 0)
    urls = "".join(f"<url><loc>{SITE}/{path}</loc></url>" for path in ["", "settings/", *(p["slug"] + "/" for p in plugins)])
    (DIST / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>', "utf-8")
    print(f"{len(plugins)} plugins:", ", ".join(f'{p["title"]} {p["versions"][0]["number"]}' for p in plugins))


main()
