"""Build a local static preview of today's signup site; opens no network connection."""
from html import escape
from pathlib import Path
from shutil import copy2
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


def document(index, modal, title):
    if modal:
        dialog = one(r'<dialog\b[^>]* id="modal-' + modal + r'"[^>]*>(.*?)</dialog>', index)
        norwegian, english = one(r'<div class="lang-no">(.*?)</div>\s*<div class="lang-en">(.*?)</div>', dialog)
        body = norwegian + '<details lang="en"><summary>English</summary>' + english + '</details>'
        if modal == "contact":
            body += one(r'(<address data-company-contact>.*?</address>)', dialog)
        body = body.replace('href="#" data-modal="modal-privacy"', 'href="/personvern/"')
    else:
        body = '<p>' + one(r'<p [^>]*data-i18n="s4_lede"[^>]*>(.*?)</p>', index) + '</p>'
    return f"""<!doctype html>
<html lang="nb" data-theme="light"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · PokeDecks</title><link rel="icon" href="/favicon.svg">
<link rel="stylesheet" href="/styles.css"><style>
body{{min-height:100vh;overflow:auto;height:auto;background:var(--fp-paper);color:var(--fp-ink)}}
main.teaser-info{{max-width:48rem;margin:auto;padding:clamp(1rem,4vw,3rem);height:auto;overflow:visible}}
.teaser-info h1{{font-size:clamp(1.65rem,5vw,2.5rem);line-height:1.2;overflow-wrap:anywhere}}
.teaser-info .modal-body{{height:auto;max-height:none;overflow:visible;padding:0}}
.teaser-info details{{margin-block:1rem}}.teaser-info summary{{cursor:pointer}}
</style></head><body><main class="teaser-info"><a href="/">Til påmeldingssiden</a>
<h1>{escape(title)}</h1><p>Gjelder påmeldingssiden før markedsplassen åpner.</p>
<div class="modal-body">{body}</div></main></body></html>"""


def build(target):
    if target.exists() or target.is_relative_to(ROOT):
        raise ValueError("Use a new directory outside the source tree")
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    pages = {route: document(index, modal, title) for route, (modal, title) in ROUTES.items()}
    footer = one(r'(<footer>.*?</footer>)', index)
    linked = footer
    for route, (modal, _) in ROUTES.items():
        if modal:
            trigger = f'href="#" data-modal="modal-{modal}"'
            if linked.count(trigger) != 1:
                raise ValueError("Missing or ambiguous footer link: " + route)
            linked = linked.replace(trigger, f'href="/{route}/"')
    linked = linked.replace('</a>\n  </div>', '</a>\n    <a href="/om-oss/"><span class="lang-no">Om oss</span><span class="lang-en" lang="en">About us</span></a>\n  </div>', 1)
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
