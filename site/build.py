"""Build the project website into site/dist from the repository's own content.

    uv run python site/build.py

The home page reads its facts from the repository: board outlines from the .kicad_pcb files, board summaries from
their READMEs, the simulation findings from simulation/README.md, and the build targets from the Makefile. The documentation pages are the repository's
Markdown files. Rebuild after any change and the site follows.
"""
import html
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import markdown
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "site" / "src"
DIST = ROOT / "site" / "dist"
REPO = os.environ.get("SITE_REPO", "jamesmorad/scintilla")
GH = f"https://github.com/{REPO}"
SITE_URL = f"https://{REPO.split('/')[0]}.github.io/{REPO.split('/')[1]}/"

esc = html.escape

BOARDS = [
    ("module", "Detector module"),
    ("breakout", "Bench breakout"),
    ("led_board", "LED pulser"),
]

# Documentation pages: (group, slug, title, source file, one-line description)
DOCS = [
    ("Design", "module-interface", "Module interface", "docs/module-interface.md",
     "The contract between the detector module and any carrier: mechanics, pinout, electrical limits, I²C devices."),
    ("Design", "dark-box", "Dark box", "docs/dark-box.md",
     "The cast aluminium enclosure, its feedthrough wall, the two set-ups and the printed parts inside."),
    ("Design", "parts", "Parts", "docs/parts.md",
     "Why each component was chosen, how part numbers are tracked, and what is in stock."),
    ("Design", "ordering", "Ordering", "docs/ordering.md",
     "What to buy for the bench set-up: boards, components, materials and equipment."),
    ("Boards", "module", "Detector module", "hardware/module/README.md",
     "The SiPM, its bias filter, current monitor, temperature sensor and calibration EEPROM."),
    ("Boards", "breakout", "Bench breakout", "hardware/breakout/README.md",
     "The carrier for bench work: bias in, both analog outputs and I²C out."),
    ("Boards", "led-board", "LED pulser", "hardware/led_board/README.md",
     "A 405 nm LED behind a terminated 50 Ω input, for single-photon calibration."),
    ("Analysis", "simulation", "Circuit simulation", "simulation/README.md",
     "The ngspice model, what was fitted and what was tested, and five design findings."),
    ("Analysis", "gamma-simulation", "Gamma simulation", "simulation/geant4/README.md",
     "Geant4 spectra and count rates in the crystal for the standard disc source and the KCl salt tub."),
    ("Project", "licence", "Licence and disclaimer", "LICENSE.md",
     "CERN-OHL-S-2.0 for hardware, MIT for software, CC BY 4.0 for documentation."),
]
PAGE_OF = {src: f"docs/{slug}.html" for _, slug, _, src, _ in DOCS}


# ------------------------------------------------------------------ templating
def partial(name):
    return (SRC / "partials" / name).read_text().strip()


def render(text, ctx):
    text = re.sub(r"\{\{>\s*(\w+)\s*\}\}", lambda m: render(partial(m.group(1) + ".html"), ctx), text)
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(ctx.get(m.group(1), "")), text)


def write(rel, text):
    p = DIST / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def git(*args):
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


# ------------------------------------------------------------------ images
def image(src, rel, width, trim=False):
    """Save a web copy of a repository image under dist/media and return its path relative to dist."""
    out = DIST / "media" / Path(rel).with_suffix(".webp")
    out.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src)
    if trim and im.mode == "RGBA":
        box = im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
        if box:
            pad = int(0.03 * max(im.size))
            im = im.crop((max(box[0] - pad, 0), max(box[1] - pad, 0),
                          min(box[2] + pad, im.width), min(box[3] + pad, im.height)))
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(out, "WEBP", quality=88, method=6)
    return out.relative_to(DIST).as_posix(), im.size


# ------------------------------------------------------------------ repository facts
def board_outline(pcb):
    """Width and height in mm of the Edge.Cuts bounding box."""
    text = pcb.read_text()
    xs, ys = [], []
    for chunk in re.split(r"\n\t\(gr_", text)[1:]:
        if '(layer "Edge.Cuts")' in chunk.split("\n\t)")[0]:
            for x, y in re.findall(r"\((?:start|end|mid|center) ([-\d.]+) ([-\d.]+)\)", chunk.split("\n\t)")[0]):
                xs.append(float(x))
                ys.append(float(y))
    return max(xs) - min(xs), max(ys) - min(ys)


def first_paragraph(md):
    for block in re.split(r"\n\s*\n", md):
        b = block.strip()
        if b and not b.startswith(("#", "<", "|", "-", "`")):
            return " ".join(b.split())
    return ""


def summary(md):
    """Opening sentences of a README, up to the first one that carries a link."""
    out = []
    for sentence in re.split(r"(?<=\.) (?=[A-Z])", first_paragraph(md)):
        if "](" in sentence:
            break
        out.append(sentence)
    return " ".join(out)


def inline(md_text):
    """Markdown for one paragraph, without the wrapping <p>."""
    out = markdown.markdown(md_text)
    return re.sub(r"^<p>|</p>$", "", out.strip())


def boards():
    out = []
    for name, title in BOARDS:
        d = ROOT / "hardware" / name
        w, h = board_outline(d / f"{name}.kicad_pcb")
        readme = (d / "README.md").read_text()
        out.append(dict(name=name, title=title, w=w, h=h,
                        blurb=summary(readme.split("\n", 1)[1]),
                        img=image(d / "render_iso.png", f"cards/{name}.png", 1200, trim=True),
                        page=PAGE_OF[f"hardware/{name}/README.md"]))
    return out


def simulation_results():
    """Numbered findings from the Results section of simulation/README.md."""
    text = (ROOT / "simulation" / "README.md").read_text()
    sec = re.search(r"^## Results\n(.*?)(?=^## |\Z)", text, re.S | re.M).group(1)
    items = re.split(r"^\*\*(\d+)\. ", sec, flags=re.M)[1:]
    out = []
    for num, body in zip(items[::2], items[1::2]):
        title, rest = body.split("**", 1)
        plots = re.findall(r"`out/([\w.-]+\.png)`", rest)
        prose = re.sub(r"`out/[\w.-]+\.png`,?\s*", "", rest)
        prose = " ".join(prose.split())
        lead = re.split(r"(?<=[a-z0-9)%])\. (?=[A-Z])", prose, maxsplit=1)[0].rstrip(".") + "."
        out.append(dict(num=int(num), title=title.strip().rstrip("."), lead=lead, plots=plots,
                        anchor=slugify(f"{num}. {title.strip()}")))
    return out


def make_targets():
    out = []
    for line in (ROOT / "Makefile").read_text().splitlines():
        m = re.match(r"^([a-z_-]+):.*?## (.+)$", line)
        if m and m.group(1) != "help":
            out.append(m.groups())
    return out


# ------------------------------------------------------------------ markdown pages
def slugify(value, sep="-"):
    """GitHub's heading anchors: lower case, punctuation removed, spaces to hyphens."""
    value = re.sub(r"<[^>]+>", "", value).strip().lower()
    return re.sub(r"\s", sep, re.sub(r"[^\w\- ]", "", value))


def rewrite_links(md, src_rel, page_rel):
    """Point links at site pages, copied images or GitHub, and make them relative to the output page."""
    src_dir = Path(src_rel).parent
    up = "../" * page_rel.count("/")

    def target(url):
        if url.startswith(SITE_URL):
            return up + url[len(SITE_URL):]
        if re.match(r"^[a-z]+:|^#", url):
            return url
        path, _, anchor = url.partition("#")
        repo_path = os.path.normpath(src_dir / path).replace(os.sep, "/")
        full = ROOT / repo_path
        frag = f"#{anchor}" if anchor else ""
        if repo_path in PAGE_OF:
            return up + PAGE_OF[repo_path] + frag
        if full.suffix.lower() in (".png", ".jpg", ".jpeg") and full.is_file():
            return up + image(full, repo_path, 1600, trim=True)[0]
        if full.suffix.lower() == ".svg" and full.is_file():
            dest = DIST / "media" / repo_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(full, dest)
            return up + f"media/{repo_path}"
        kind = "tree" if full.is_dir() else "blob"
        return f"{GH}/{kind}/main/{repo_path}{frag}"

    md = re.sub(r"\]\(([^)\s]+)\)", lambda m: f"]({target(m.group(1))})", md)
    md = re.sub(r'(<img [^>]*src=")([^"]+)(")', lambda m: m.group(1) + target(m.group(2)) + m.group(3), md)
    return md


def md_page(src_rel, page_rel):
    md = (ROOT / src_rel).read_text()
    md = rewrite_links(md, src_rel, page_rel)
    conv = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "sane_lists"],
                             extension_configs={"toc": {"slugify": slugify, "toc_depth": "2-3"}})
    body = conv.convert(md)
    m = re.match(r"\s*<h1[^>]*>(.*?)</h1>\s*", body, re.S)
    title = re.sub(r"<[^>]+>", "", m.group(1)) if m else ""
    if m:
        body = body[m.end():]
    body = re.sub(r"<table>", '<div class="table"><table>', body).replace("</table>", "</table></div>")
    body = re.sub(r"(<img )", r'\1loading="lazy" ', body)
    tokens = [t for h in conv.toc_tokens for t in ([h] if h["level"] == 2 else h.get("children", []))]
    toc = [(t["id"], re.sub(r"<[^>]+>", "", t["name"])) for t in tokens]
    # numbered findings written as bold paragraphs ("**1. Title.**") get anchors too
    body = re.sub(r"<p><strong>(\d+)\. (.*?)</strong>",
                  lambda m: f'<p id="{slugify(m.group(1) + ". " + m.group(2).rstrip("."))}"><strong>{m.group(1)}. {m.group(2)}</strong>', body)
    return title, body, toc


# ------------------------------------------------------------------ page sections
def nav(root, current=""):
    items = [("Assembly", "#assembly"), ("Hardware", "#hardware"), ("Simulation", "#simulation"),
             ("Docs", "docs/module-interface.html")]
    links = []
    for label, href in items:
        url = root + href
        cur = ' aria-current="page"' if label == current else ""
        links.append(f'<a href="{url}"{cur}>{label}</a>')
    return "\n".join(links)


def board_cards(bs):
    cards = []
    for b in bs:
        src, (w, h) = b["img"]
        cards.append(f"""
<article class="board">
  <a class="board-media" href="{b['page']}"><img src="{src}" width="{w}" height="{h}" alt="{esc(b['title'])}, rendered" loading="lazy"></a>
  <div class="board-body">
    <h3><a href="{b['page']}">{esc(b['title'])}</a></h3>
    <p class="dims num">{b['w']:g} × {b['h']:g} mm</p>
    <p>{esc(b['blurb'])}</p>
    <div class="links">
      <a href="{GH}/blob/main/hardware/{b['name']}/{b['name']}_sch.pdf">Schematic</a>
      <a href="{GH}/tree/main/hardware/{b['name']}/fab">Gerbers</a>
      <a href="{GH}/blob/main/hardware/{b['name']}/bom.csv">BOM</a>
      <a href="{GH}/blob/main/hardware/{b['name']}/make_pcb.py">Layout script</a>
    </div>
  </div>
</article>""")
    return "\n".join(cards)


def results_list(rs):
    page = PAGE_OF["simulation/README.md"]
    items = []
    for r in rs:
        fig = ""
        if r["plots"]:
            p = r["plots"][0]
            src, (w, h) = image(ROOT / "simulation" / "out" / p, f"simulation/out/{p}", 1600)
            fig = f'<figure><img src="{src}" width="{w}" height="{h}" alt="Simulation plot: {esc(r["title"])}" loading="lazy"></figure>'
        items.append(f"""
<li class="result">
  <div class="result-text">
    <span class="result-num num">{r['num']:02d}</span>
    <h3>{inline(r['title'])}</h3>
    <p>{inline(r['lead'])}</p>
    <a class="more" href="{page}#{r['anchor']}">Details</a>
  </div>
  {fig}
</li>""")
    return "\n".join(items)


def targets_block(ts):
    rows = "\n".join(f'<div><code>make {esc(t)}</code><span>{esc(d)}</span></div>' for t, d in ts)
    return f'<div class="terminal" role="list" aria-label="Make targets">{rows}</div>'


def docs_index():
    return "\n".join(f'<a class="doc-link" href="docs/{slug}.html"><span class="eyebrow">{esc(g)}</span>'
                     f'<strong>{esc(title)}</strong><span>{esc(desc)}</span></a>'
                     for g, slug, title, _, desc in DOCS)


def sidebar(current):
    groups = {}
    for g, slug, title, _, _ in DOCS:
        groups.setdefault(g, []).append((slug, title))
    out = []
    for g, pages in groups.items():
        links = "".join(f'<a href="{slug}.html"{" aria-current=page" if slug == current else ""}>{esc(t)}</a>'
                        for slug, t in pages)
        out.append(f'<div class="side-group"><h4>{esc(g)}</h4>{links}</div>')
    return "\n".join(out)


# ------------------------------------------------------------------ assembly
def copy_static():
    shutil.rmtree(DIST, ignore_errors=True)
    for d in ("css", "js"):
        shutil.copytree(SRC / d, DIST / d)
    shutil.copytree(ROOT / "site" / "assets", DIST / "assets")
    (DIST / "favicon.svg").write_text(
        partial("mark.svg").replace('stroke="currentColor"', 'stroke="#121315"').replace("var(--accent)", "#1f8a4c"))
    (DIST / ".nojekyll").write_text("")


def viewer_markup(full):
    brand = ""
    if full:
        brand = (f'<a class="brand" href="./" style="text-decoration:none"><h1>{partial("mark.svg")}Scintilla</h1>'
                 "<p>Detector assembly in its dark box</p></a>")
    return render(partial("viewer.html"), {"stage_class": "full" if full else "inline", "brand": brand})


def main():
    copy_static()
    sha = git("rev-parse", "HEAD")
    date = git("log", "-1", "--format=%cI")
    built = datetime.fromisoformat(date).strftime("%-d %B %Y") if date else ""
    bs = boards()
    rs = simulation_results()
    base = {
        "gh": GH, "gh_short": f"github.com/{REPO}", "site_url": SITE_URL, "mark": partial("mark.svg"),
        "commit": sha[:7], "commit_url": f"{GH}/commit/{sha}" if sha else GH, "updated": built,
    }

    home = dict(base, root="", home="./", nav=nav(""),
                hero_img=image(ROOT / "hardware/module/render_iso.png", "hero/module.png", 1600, trim=True)[0],
                boards=board_cards(bs), results=results_list(rs),
                targets=targets_block(make_targets()), docs=docs_index(),
                viewer_inline=viewer_markup(False))
    write("index.html", render((SRC / "index.html").read_text(), home))

    write("viewer.html", render((SRC / "viewer.html").read_text(), dict(base, root="", viewer_full=viewer_markup(True))))

    tpl = (SRC / "doc.html").read_text()
    for i, (group, slug, label, src, desc) in enumerate(DOCS):
        rel = f"docs/{slug}.html"
        title, body, toc = md_page(src, rel)
        prev_ = DOCS[i - 1] if i > 0 else None
        next_ = DOCS[i + 1] if i + 1 < len(DOCS) else None
        pager = ""
        if prev_:
            pager += f'<a class="prev" href="{prev_[1]}.html"><span>Previous</span>{esc(prev_[2])}</a>'
        if next_:
            pager += f'<a class="next" href="{next_[1]}.html"><span>Next</span>{esc(next_[2])}</a>'
        toc_html = "".join(f'<a href="#{i_}">{esc(t)}</a>' for i_, t in toc)
        write(rel, render(tpl, dict(base, root="../", home="../", nav=nav("../", "Docs"), title=esc(title), group=esc(group),
                                    body=body, sidebar=sidebar(slug), toc=toc_html, pager=pager,
                                    source=f"{GH}/blob/main/{src}",
                                    description=esc(desc))))

    print(f"site/dist: {sum(1 for _ in DIST.rglob('*') if _.is_file())} files")


if __name__ == "__main__":
    main()
