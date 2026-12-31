"""Draws the logo ideas as SVG files plus one comparison page."""
import math, pathlib
here = pathlib.Path(__file__).parent
def arc(r, a, b, color, w, cap="butt"):
    p = lambda d: (128 + r*math.sin(math.radians(d)), 128 - r*math.cos(math.radians(d)))
    (x1, y1), (x2, y2) = p(a), p(b)
    return f'<path d="M{x1:.2f} {y1:.2f}A{r} {r} 0 {int(b-a>180)} 1 {x2:.2f} {y2:.2f}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="{cap}"/>'
def tile(c): return f'<rect width="256" height="256" rx="56" fill="{c}"/>'
petal = lambda a, c: f'<path transform="rotate({a} 128 128)" d="M122 122V34H72a22 22 0 0 0-22 22v44a22 22 0 0 0 22 22z" fill="{c}"/>'
page = lambda a, c: f'<rect transform="rotate({a} 128 196)" x="80" y="52" width="96" height="132" rx="14" fill="{c}"/>'
O = {
 "1": ("Four apps", "#1B2A4A", tile("#F3F5FA") + petal(0,"#2F6BFF") + petal(90,"#18A873") + petal(180,"#E5484D") + petal(270,"#F59A23")),
 "2": ("Degree", "#0E1726", tile("#0E1726") + '<circle cx="114" cy="142" r="58" fill="none" stroke="#fff" stroke-width="30"/><circle cx="200" cy="60" r="17" fill="none" stroke="#FFB020" stroke-width="13"/>'),
 "3": ("Page in orbit", "#0B6E63", tile("#0B6E63") + arc(90,40,325,"#8FE3CF",16,"round") + '<path d="M94 76h46l28 28v72a10 10 0 0 1-10 10H94a10 10 0 0 1-10-10V86a10 10 0 0 1 10-10z" fill="#fff"/><path d="M140 76v18a10 10 0 0 0 10 10h18z" fill="#8FE3CF"/><path d="M104 128h44M104 148h44M104 168h26" stroke="#0B6E63" stroke-width="9" stroke-linecap="round"/>'),
 "4": ("Fanned pages", "#5B2BD9", tile("#5B2BD9") + page(-24,"#FF8A5B") + page(24,"#FFD166") + page(0,"#fff") + '<circle cx="128" cy="118" r="25" fill="none" stroke="#5B2BD9" stroke-width="13"/>'),
 "5": ("360 number", "#C2362B", tile("#C2362B") + '<text x="128" y="162" text-anchor="middle" font-family="Segoe UI Black,Arial Black" font-weight="900" font-size="104" letter-spacing="-5" fill="#fff">360</text>'),
 "6": ("Turning ring", "#111", tile("#fff") + '<rect x="2" y="2" width="252" height="252" rx="54" fill="none" stroke="#DDE1E8" stroke-width="4"/>' + arc(72,8,112,"#111827",36) + arc(72,128,232,"#111827",36) + arc(72,248,352,"#FF5A36",36)),
}
cards = ""
for k, (n, c, body) in O.items():
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">{body}</svg>'
    (here / f"option-{k}.svg").write_text(svg, encoding="utf-8")
    s = lambda px: svg.replace("<svg ", f'<svg width="{px}" height="{px}" ', 1)
    cards += f'<div class=c><h2>{k}. {n}</h2><div class=r>{s(150)}<div class=s>{s(48)}{s(32)}{s(16)}</div></div><div class=w style="color:{c}">{s(34)}OFFICE <b>360</b></div></div>'
(here / "options.html").write_text(f'''<meta charset=utf-8><style>body{{margin:0;padding:30px;background:#E9ECF1;font-family:Segoe UI;display:grid;grid-template-columns:repeat(3,1fr);gap:22px}}
.c{{background:#fff;border-radius:14px;padding:20px 26px}}h2{{font-size:19px;margin:0 0 16px;color:#333}}.r{{display:flex;gap:26px;align-items:center}}.s{{display:flex;flex-direction:column;gap:14px;align-items:center}}
.w{{display:flex;align-items:center;gap:10px;font-size:27px;margin-top:20px;white-space:pre}}</style>{cards}''', encoding="utf-8")
