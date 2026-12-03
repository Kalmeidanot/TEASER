"""Build a local static preview of today's signup site; opens no network connection."""
from html import escape
from pathlib import Path
from shutil import copy2
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ROUTES = {
    "vilkar": ("terms", "Vilkår for lanseringsvarselet"),
    "personvern": ("privacy", "Personvern ved påmelding"),
    "cookies": ("cookies", "Informasjonskapsler og lokal lagring på teaseren"),
    "kontakt": ("contact", "Kontakt oss"),
    "om-oss": (None, "Om PokeDecks"),
}


def one(pattern, html):
    matches = re.findall(pattern, html, flags=re.S)
    if len(matches) != 1:
        raise ValueError(f"Expected one matching teaser element: {pattern}")
    return matches[0]


def document(index, modal, signup_title, market):
    title = market["title"]
    if modal:
        dialog = one(r'<dialog\b[^>]* id="modal-' + modal + r'"[^>]*>(.*?)</dialog>', index)
        norwegian, english = one(r'<div class="lang-no">(.*?)</div>\s*<div class="lang-en">(.*?)</div>', dialog)
        body = norwegian + '<details lang="en"><summary>English</summary>' + english + '</details>'
        if modal == "contact":
            body += one(r'(<address data-company-contact>.*?</address>)', dialog)
        body = body.replace('href="#" data-modal="modal-privacy"', 'href="/personvern/"')
    elif signup_title:
        body = '<p>' + one(r'<p [^>]*data-i18n="s4_lede"[^>]*>(.*?)</p>', index) + '</p>'
    else:
        body = ""
    signup = (f'<section aria-label="Påmeldingssiden"><h2>{escape(signup_title)}</h2>{body}</section>' if body else "")
    return f"""<!doctype html>
<html lang="nb" data-theme="light"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · PokeDecks</title><link rel="icon" href="/favicon.svg">
<link rel="stylesheet" href="/styles.css"><style>
body{{min-height:100vh;overflow:auto;height:auto;background:var(--fp-paper);color:var(--fp-ink)}}
main.teaser-info{{max-width:48rem;margin:auto;padding:clamp(1rem,4vw,3rem);height:auto;overflow:visible}}
.teaser-info h1{{font-size:clamp(1.65rem,5vw,2.5rem);line-height:1.2;overflow-wrap:anywhere}}
.teaser-info .modal-body{{height:auto;max-height:none;overflow:visible;padding:0}}
.teaser-info table{{width:100%;border-collapse:collapse;overflow-wrap:anywhere}}
.teaser-info td,.teaser-info th{{padding:.45rem;text-align:left;vertical-align:top;border-bottom:1px solid currentColor}}
.teaser-info details{{margin-block:1rem}}.teaser-info summary{{cursor:pointer}}
</style></head><body><main class="teaser-info"><a href="/">Til påmeldingssiden</a>
<h1>{escape(title)}</h1><p>Markedsplassen er under forberedelse. Markedsplassens tekster gjelder fra offentlig åpning. Dato for ikrafttredelse er ikke fastsatt.</p>
{signup}
<article aria-label="Markedsplassen" data-legal-document><h2>Markedsplassen</h2>{market["html"]}</article></main></body></html>"""


def build(target):
    if target.exists() or target.is_relative_to(ROOT):
        raise ValueError("Use a new directory outside the source tree")
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    documents = json.loads((ROOT / "tools/approved-legal.json").read_text(encoding="utf8"))
    if documents["sourceSha256"] != "944068739b9539ab47a73ca5ccae0e8b3d037d7050ec3f7493f44c3c9ed32432":
        raise ValueError("Unexpected marketplace text version")
    if documents.get("privacyAddendumSha256") != "851738a3c504549cd25b1c6444e8fde1f631f09e209a9ad65372cd22e40ddc02":
        raise ValueError("Unexpected marketplace privacy revision")
    if set(documents["pages"]) != {*ROUTES, "giveaway-vilkar"}:
        raise ValueError("Expected six marketplace texts")
    pages = {route: document(index, *ROUTES.get(route, (None, None)), market)
             for route, market in documents["pages"].items()}
    footer = one(r'(<footer>.*?</footer>)', index)
    linked = footer
    for route, (modal, _) in ROUTES.items():
        if modal:
            trigger = f'href="#" data-modal="modal-{modal}"'
            if linked.count(trigger) != 1:
                raise ValueError("Missing or ambiguous footer link: " + route)
            linked = linked.replace(trigger, f'href="/{route}/"')
    linked = linked.replace('</a>\n  </div>', '</a>\n    <a href="/giveaway-vilkar/">Giveaway-vilkår</a>\n    <a href="/om-oss/"><span class="lang-no">Om oss</span><span class="lang-en" lang="en">About us</span></a>\n  </div>', 1)
    if 'href="/om-oss/"' not in linked:
        raise ValueError("Missing footer link for Om oss")
    target.mkdir(parents=True)
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    for name in filter(None, tracked):
        if (name.startswith("Images/") or name.startswith("favicon") or name in
                {"app-icon-180.png", "styles.css", "script.js", "sitemap.xml", "robots.txt"}):
            destination = target / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            copy2(ROOT / name, destination)
    (target / "index.html").write_text(index.replace(footer, linked), encoding="utf-8")
    for route, content in pages.items():
        directory = target / route
        directory.mkdir()
        (directory / "index.html").write_text(content, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python tools/teaser_preview.py NEW_LOCAL_DIRECTORY")
    build(Path(sys.argv[1]).resolve())
