"""Génère guide.html puis Guide_Interface_Lumen.pdf (via Edge headless).

Usage : python build.py
Chaque page associe une capture d'écran à des repères numérotés (x, y en % de l'image)
et à une légende qui explique le rôle de chaque élément.
"""
from __future__ import annotations

import html
import subprocess
from pathlib import Path

from content import PAGES

HERE = Path(__file__).parent
FONTS = (HERE / "../../frontend/node_modules/@fontsource-variable").resolve()
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def rich(t: str) -> str:
    """Échappe le texte puis applique `code` et **gras**."""
    out, code, bold = [], False, False
    t = html.escape(t)
    i = 0
    while i < len(t):
        if t[i] == "`":
            out.append("</code>" if code else "<code>")
            code = not code
            i += 1
        elif t.startswith("**", i):
            out.append("</b>" if bold else "<b>")
            bold = not bold
            i += 2
        else:
            out.append(t[i])
            i += 1
    return "".join(out)


def png_size(img: str) -> tuple[int, int]:
    data = (HERE / "img" / f"{img}.png").read_bytes()[16:24]
    return int.from_bytes(data[:4], "big"), int.from_bytes(data[4:], "big")


def figure(img: str, marks: list, cls: str = "", crop=None, max_w: float = 176, max_h: float = 158) -> str:
    """Capture avec repères. crop = (x0, y0, x1, y1) en % de l'image pour zoomer sur une zone."""
    x0, y0, x1, y1 = crop or (0, 0, 100, 100)
    cw, ch = x1 - x0, y1 - y0
    W, H = png_size(img)
    aspect = (cw * W) / (ch * H)
    w = min(max_w, max_h * aspect)
    pins = "".join(
        f'<span class="pin" style="left:{(x - x0) / cw * 100:.2f}%;top:{(y - y0) / ch * 100:.2f}%">{n}</span>'
        for n, x, y, *_ in marks
    )  # n : numéro déjà renuméroté par renumber()
    style = "" if "cover" in cls else f"width:{w:.1f}mm;"
    img_style = (f"width:{100 * 100 / cw:.3f}%;margin-left:{-x0 * 100 / cw:.3f}%;"
                 f"margin-top:{-y0 * 100 / cw * H / W:.3f}%")
    return (f'<div class="shot {cls}" style="{style}aspect-ratio:{aspect:.4f}">'
            f'<img src="img/{img}.png" style="{img_style}">{pins}</div>')


def legend(marks: list) -> str:
    items = []
    for n, _x, _y, title, text in marks:
        items.append(f'<li><span class="num">{n}</span><div><b>{rich(title)}</b>'
                     f'<p>{rich(text)}</p></div></li>')
    dense = " dense" if len(marks) > 9 or sum(len(m[4]) for m in marks) > 1500 else ""
    return f'<ol class="legend{dense}">{"".join(items)}</ol>'


def page(p: dict, idx: int, total: int) -> str:
    kind = p.get("kind", "shot")
    head = ""
    if kind not in ("cover",):
        head = (f'<header><span class="sec">{p.get("sec", "")}</span>'
                f'<h2>{rich(p["title"])}</h2><span class="pg">{idx}/{total}</span></header>')
    intro = f'<p class="intro">{rich(p["intro"])}</p>' if p.get("intro") else ""
    note = f'<div class="note">{rich(p["note"])}</div>' if p.get("note") else ""

    if kind == "cover":
        body = f"""
        <div class="cover">
          <div class="brand"><div class="logo">{{ }}</div><div><div class="bn">Lumen</div>
          <div class="bs">Assistant intelligent de revue de code Python</div></div></div>
          <h1>Guide de <span class="grad">l'interface</span></h1>
          <p class="lead">{rich(p["intro"])}</p>
          {figure(p["img"], [], "cover-shot")}
          <div class="meta">{rich(p["meta"])}</div>
        </div>"""
    elif kind == "text":
        blocks = "".join(f'<div class="card"><h3>{rich(t)}</h3><p>{rich(x)}</p></div>'
                         for t, x in p["blocks"])
        body = f'{intro}<div class="cards c{p.get("cols", 2)}">{blocks}</div>{note}'
    elif kind == "pipeline":
        steps = "".join(
            f'<div class="step"><div class="sn">{i}</div><h4>{rich(t)}</h4><p>{rich(x)}</p></div>'
            for i, (t, x) in enumerate(p["steps"], 1))
        body = f'{intro}<div class="pipe">{steps}</div>{note}'
    elif kind == "duo":
        a, b = p["imgs"]
        fa = figure(a[0], a[1], crop=a[3] if len(a) > 3 else None, max_w=128, max_h=92)
        fb = figure(b[0], b[1], crop=b[3] if len(b) > 3 else None, max_w=128, max_h=92)
        body = (f'{intro}<div class="duo"><div>{fa}<div class="cap">{rich(a[2])}</div></div>'
                f'<div>{fb}<div class="cap">{rich(b[2])}</div></div></div>'
                f'{legend(a[1] + b[1])}{note}')
        body = body.replace('<ol class="legend">', '<ol class="legend cols">')
    else:
        mh = 168 - (12 if p.get("intro") else 0) - (14 if p.get("note") else 0)
        body = (f'{intro}<div class="split"><div class="left">{figure(p["img"], p["marks"], crop=p.get("crop"), max_w=p.get("max_w", 176), max_h=mh)}'
                f'{note}</div><div class="right">{legend(p["marks"])}</div></div>')
    return f'<section class="page k-{kind}">{head}{body}</section>'


CSS = f"""
@font-face {{ font-family: Inter; src: url('{(FONTS / "inter/files/inter-latin-wght-normal.woff2").as_uri()}') format('woff2'); font-weight: 100 900; }}
@font-face {{ font-family: Inter; src: url('{(FONTS / "inter/files/inter-latin-ext-wght-normal.woff2").as_uri()}') format('woff2'); font-weight: 100 900; unicode-range: U+0100-024F, U+2000-206F, U+20AC; }}
@font-face {{ font-family: JBM; src: url('{(FONTS / "jetbrains-mono/files/jetbrains-mono-latin-wght-normal.woff2").as_uri()}') format('woff2'); font-weight: 100 900; }}
@page {{ size: A4 landscape; margin: 0; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ font-family: Inter, 'Segoe UI', sans-serif; color: #1e2233; background: #fff; font-size: 9.6pt; line-height: 1.45; }}
.page {{ width: 297mm; height: 210mm; padding: 11mm 13mm 10mm; page-break-after: always; position: relative; overflow: hidden;
  background: radial-gradient(120% 80% at 100% 0%, #f3efff 0%, #fff 45%) ; }}
.page::before {{ content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4mm; background: linear-gradient(#8b5cf6, #22d3ee); }}
header {{ display: flex; align-items: baseline; gap: 4mm; margin-bottom: 5mm; border-bottom: 0.3mm solid #e6e3f3; padding-bottom: 2.5mm; }}
header .sec {{ font: 600 8pt JBM, monospace; color: #7c3aed; background: #f1ebff; border-radius: 2mm; padding: 0.8mm 2.2mm; }}
header h2 {{ font-size: 17pt; font-weight: 700; letter-spacing: -0.02em; color: #0f1222; flex: 1; }}
header .pg {{ font: 8pt JBM, monospace; color: #9aa0b4; }}
.intro {{ font-size: 10pt; color: #3b4157; margin-bottom: 3.5mm; }}
code {{ font-family: JBM, monospace; font-size: 0.9em; background: #f1ebff; color: #5b21b6; padding: 0.1em 0.35em; border-radius: 1mm; }}
.split {{ display: grid; grid-template-columns: max-content 1fr; gap: 7mm; }}
.split .left .note {{ width: 0; min-width: 100%; box-sizing: border-box; }}
.split .legend {{ min-width: 72mm; }}
.shot {{ position: relative; border-radius: 3mm; overflow: hidden; box-shadow: 0 2mm 7mm rgba(40, 20, 90, .25); border: 0.3mm solid #2a2440; }}
.shot img {{ display: block; width: 100%; }}
.pin {{ position: absolute; transform: translate(-50%, -50%); width: 6.2mm; height: 6.2mm; border-radius: 50%;
  background: #ff3d7f; color: #fff; font: 700 8.5pt Inter; display: grid; place-items: center;
  box-shadow: 0 0 0 0.7mm #fff, 0 1mm 3mm rgba(0,0,0,.45); }}
.legend {{ list-style: none; display: flex; flex-direction: column; gap: 2.4mm; }}
.legend li {{ display: flex; gap: 2.6mm; align-items: flex-start; break-inside: avoid; }}
.legend.dense {{ gap: 1.5mm; }} .legend.dense p {{ font-size: 8pt; line-height: 1.35; }} .legend.dense b {{ font-size: 9pt; }}
.legend .num {{ flex: none; width: 5.6mm; height: 5.6mm; border-radius: 50%; background: #ff3d7f; color: #fff; font: 700 8pt Inter; display: grid; place-items: center; margin-top: 0.3mm; }}
.legend b {{ font-size: 9.6pt; color: #0f1222; }}
.legend p {{ font-size: 8.7pt; color: #4a5068; }}
.legend.cols {{ display: block; columns: 2; column-gap: 8mm; margin-top: 4mm; }}
.legend.cols li {{ margin-bottom: 2.2mm; }}
.note {{ margin-top: 4mm; border-left: 1mm solid #22d3ee; background: #ecfeff; padding: 2.5mm 4mm; border-radius: 0 2mm 2mm 0; font-size: 9pt; color: #164e63; }}
.duo {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; justify-items: center; }}
.cap {{ font-size: 8.5pt; color: #6b7088; margin-top: 1.5mm; text-align: center; }}
.cards {{ display: grid; gap: 4mm; }}
.cards.c2 {{ grid-template-columns: 1fr 1fr; }} .cards.c3 {{ grid-template-columns: 1fr 1fr 1fr; }}
.card {{ border: 0.3mm solid #e6e3f3; border-radius: 3mm; padding: 4mm 5mm; background: #fff; box-shadow: 0 1mm 3mm rgba(60,40,120,.06); }}
.card h3 {{ font-size: 11pt; color: #4c1d95; margin-bottom: 1.2mm; }}
.card p {{ font-size: 9.2pt; color: #3b4157; }}
.pipe {{ display: grid; grid-template-columns: repeat(7, 1fr); gap: 3mm; margin-top: 2mm; }}
.step {{ border: 0.3mm solid #e6e3f3; border-radius: 3mm; padding: 3.5mm; background: #fff; position: relative; }}
.step .sn {{ width: 8mm; height: 8mm; border-radius: 2.5mm; background: linear-gradient(135deg,#8b5cf6,#22d3ee); color: #fff; font-weight: 700; display: grid; place-items: center; margin-bottom: 2mm; }}
.step h4 {{ font-size: 10pt; color: #0f1222; margin-bottom: 1mm; }}
.step p {{ font-size: 8.4pt; color: #4a5068; }}
.page.k-cover {{ background: radial-gradient(60% 70% at 10% 5%, rgba(139,92,246,.40), transparent 70%), radial-gradient(45% 55% at 95% 75%, rgba(34,211,238,.22), transparent 70%), #07080d; color: #e2e8f0; padding: 14mm 18mm; }}
.page.k-cover::before {{ width: 0; }}
.cover {{ position: relative; height: 100%; }}
.brand {{ display: flex; gap: 4mm; align-items: center; }}
.logo {{ width: 12mm; height: 12mm; border-radius: 3.5mm; background: linear-gradient(135deg,#8b5cf6,#22d3ee); display: grid; place-items: center; font: 700 13pt JBM; color: #fff; }}
.grad {{ color: #a78bfa; }}
.bn {{ font-size: 15pt; font-weight: 700; color: #fff; }} .bs {{ font-size: 9.5pt; color: #94a3b8; }}
.cover h1 {{ font-size: 34pt; letter-spacing: -0.03em; margin: 9mm 0 2mm; color: #fff; }}
.cover .lead {{ font-size: 11pt; color: #cbd5e1; max-width: 120mm; }}
.cover-shot {{ position: absolute; right: 0; bottom: 14mm; width: 150mm; border-color: #3b3360; box-shadow: 0 6mm 20mm rgba(139,92,246,.45); }}
.cover .meta {{ position: absolute; left: 0; bottom: 0; font-size: 8.5pt; color: #64748b; }}
.cover .meta code {{ background: #1c1f2e; color: #c4b5fd; }}
"""


def renumber(p: dict) -> None:
    n = 1
    groups = [p["marks"]] if "marks" in p else [im[1] for im in p.get("imgs", [])]
    for g in groups:
        for i, m in enumerate(g):
            g[i] = (n, *m[1:])
            n += 1


def main() -> None:
    for p in PAGES:
        renumber(p)
    total = len(PAGES)
    body = "".join(page(p, i, total) for i, p in enumerate(PAGES, 1))
    doc = (f'<!doctype html><html lang="fr"><head><meta charset="utf-8">'
           f'<title>Lumen — Guide de l\'interface</title><style>{CSS}</style></head><body>{body}</body></html>')
    out = HERE / "guide.html"
    out.write_text(doc, encoding="utf-8")
    pdf = HERE.parent / "Guide_Interface_Lumen.pdf"
    subprocess.run([EDGE, "--headless=new", "--no-pdf-header-footer", "--allow-file-access-from-files",
                    f"--print-to-pdf={pdf}", out.as_uri()], check=True, timeout=180,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("PDF :", pdf, f"({pdf.stat().st_size // 1024} Ko, {total} pages)")


if __name__ == "__main__":
    main()
