"""Plan de l'instance et inventaire. Toutes les coordonnées viennent des données."""

from base64 import b64encode
from collections import Counter
from html import escape
from math import isfinite
from pathlib import Path


def svg_image(svg: str, alt: str) -> str:
    encoded = b64encode(svg.encode()).decode("ascii")
    return f'<img alt="{escape(alt)}" src="data:image/svg+xml;base64,{encoded}">'


def check_positions(instance, blocks):
    """Contrat d'affichage, pas un contrôle de validité du placement."""
    expected = {part["id"] for part in instance["components"]}
    if len(blocks) != len(expected) or {part["id"] for part in blocks} != expected:
        raise ValueError("La projection doit contenir tous les composants, une seule fois chacun.")
    for part in blocks:
        if not all(isfinite(part[dim]) for dim in ("x", "y", "width", "height")):
            raise ValueError("La projection contient une coordonnée ou une dimension non finie.")
        if min(part["width"], part["height"]) <= 0:
            raise ValueError("La projection contient des dimensions non positives.")
    return blocks


def board_svg(instance, positions=(), extent_positions=()):
    """Même facteur pour x et y ; la fenêtre inclut aussi les terminaux extérieurs."""
    w, h = instance["metadata"]["outline"]
    pins = instance["terminals"]
    extents = [*positions, *extent_positions]
    xs = [0, w, *(p["x"] for p in pins), *(p["x"] for p in extents),
          *(p["x"] + p["width"] for p in extents)]
    ys = [0, h, *(p["y"] for p in pins), *(p["y"] for p in extents),
          *(p["y"] + p["height"] for p in extents)]
    left, right, bottom, top = min(xs), max(xs), min(ys), max(ys)
    scale = min(472 / (right - left), 340 / (top - bottom))
    x0, y0 = 280 - (left + right) * scale / 2, 202 + (bottom + top) * scale / 2
    x = lambda value: f"{x0 + value * scale:.6f}"
    y = lambda value: f"{y0 - value * scale:.6f}"
    circles = []
    placements = []
    for component in positions:
        uid = escape(str(component["id"]))
        rw, rh = component["width"] * scale, component["height"] * scale
        placements.append(f'<rect class="placed" data-component="{uid}" '
                          f'x="{x(component["x"])}" y="{y(component["y"] + component["height"])}" '
                          f'width="{rw:.6f}" height="{rh:.6f}"><title>{uid}</title></rect>')
        if rw >= 8 * len(uid) and rh > 18:
            cx, cy = x(component["x"] + component["width"] / 2), y(component["y"] + component["height"] / 2)
            placements.append(f'<text class="placed-label" x="{cx}" y="{cy}" text-anchor="middle" '
                              f'dominant-baseline="middle">{uid}</text>')
    for pin in pins:
        px, py = pin["x"], pin["y"]
        outside = not (0 <= px <= w and 0 <= py <= h)
        color = "pin outside" if outside else "pin fixed"
        r = 3.2 if len(pins) < 150 else 1.85
        circles.append(f'<circle class="{color}" data-terminal="{escape(str(pin["id"]))}" '
                       f'cx="{x(px)}" cy="{y(py)}" r="{r}">'
                       f'<title>{escape(str(pin["id"]))} · x {px} · y {py}</title></circle>')
    wpx, hpx = w * scale, h * scale
    ytop = y(h)
    xleft = x(0)
    # Axes numérotés le long du contour, pas le moindre trajet inventé.
    rulings = []
    for i in range(1, 8):
        dx, dy = x(i * w / 8), y(i * h / 8)
        rulings.append(f'<path class="minor" d="M {dx} {y(0)} V {ytop} M {xleft} {dy} H {x(w)}"/>')
    for i in range(0, 5):
        dx, dy = x(i * w / 4), y(i * h / 4)
        rulings.append(f'<path class="tick" d="M{dx} {y0+3:.6f}v8 M{x0-3:.6f} {dy}h-8"/>')
        if i > 0 or i == 4:
            rulings.append(f'<text x="{x0-16:.6f}" y="{dy}" text-anchor="end" dominant-baseline="middle">'
                           f'{i*h/4:g}</text>')
        rulings.append(f'<text x="{dx}" y="{y0+27:.6f}" text-anchor="middle">{i*w/4:g}</text>')
    marks = ''.join(
        f'<path class="corner" d="M{x(a)} {y(b)}h{12*s} m{-12*s} 0v{12*t}"/>'
        for a, b, s, t in ((0, 0, 1, -1), (0, h, 1, 1), (w, 0, -1, -1), (w, h, -1, 1))
    )
    return f"""<svg class="board" viewBox="0 0 560 430" role="img"
        aria-label="Contour de {w} par {h}, {len(pins)} terminaux fixes, {len(positions)} composants positionnés">
      <rect class="outline" x="{xleft}" y="{ytop}" width="{wpx:.6f}" height="{hpx:.6f}"/>
      {''.join(rulings)}{marks}{''.join(placements)}{''.join(circles)}
      <text class="axis" x="{x(w)}" y="{y0+44:.6f}" text-anchor="end">X →</text>
      <text class="axis" x="{x0-15:.6f}" y="{float(ytop)-11:.6f}" text-anchor="end">↑ Y</text>
    </svg>"""


def _inventory(instance):
    parts = instance["components"]
    scale = min(39 / max(part["width"] for part in parts),
                30 / max(part["height"] for part in parts))
    counts = Counter(p for net in instance["nets"] for p in set(net))
    cards = []
    for part in parts:
        uid = escape(str(part["id"]))
        w, h = part["width"], part["height"]
        dw, dh = w * scale, h * scale
        nets = counts[part["id"]]
        cards.append(f'<button class="part" type="button" aria-pressed="false" data-component="{uid}" '
                     f'data-info="{uid} · {w} × {h} · {nets} réseau{"x" if nets != 1 else ""}">'
                     f'<svg viewBox="0 0 50 36" aria-hidden="true"><rect x="{(50-dw)/2:.3f}" '
                     f'y="{(36-dh)/2:.3f}" width="{dw:.3f}" height="{dh:.3f}"/></svg>'
                     f'<span><strong>{uid}</strong><small>{w} × {h}</small></span></button>')
    return ''.join(cards)


def overview_html(instance, positions=(), extent_positions=(), phase=""):
    """Document local : pas d'accès réseau, pas d'envoi des événements au serveur."""
    pins = instance["terminals"]
    parts = instance["components"]
    w, h = instance["metadata"]["outline"]
    out = sum(not (0 <= p["x"] <= w and 0 <= p["y"] <= h) for p in pins)
    diagram = board_svg(instance, positions, extent_positions)
    basename = "Composants placés" if positions else "Composants à placer"
    state = escape(phase) if positions else "Avant placement"
    feedback = ("Positions fournies par le moteur." if positions else
                "Gabarits à la même échelle, sans position sur le PCB.")
    legend = '<span class="external">Hors contour · %d</span>' % out if out else ''
    style = Path(__file__).with_name("scene.css").read_text(encoding="utf-8")
    script = Path(__file__).with_name("scene.js").read_text(encoding="utf-8")
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta http-equiv="Content-Security-Policy"
          content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'">
    <title>Plan et composants du PCB</title><style>{style}</style></head><body>
    <main>
      <section class="scene" aria-label="Plan de la carte">
        <div class="dotfield" aria-hidden="true"></div>
        <div class="scene-head"><div><span class="micro">PLAN 01 / VUE DU DESSUS</span>
          <h2>{w} <span>×</span> {h}</h2></div><span class="status">{state}</span></div>
        <div class="board-wrap">{diagram}</div>
        <div class="scene-foot"><span>Contour PCB</span><span class="fixed">Terminaux fixes · {len(pins)}</span>{legend}</div>
      </section>
      <section class="inventory" aria-label="{basename}">
        <div class="inventory-head"><div><span class="micro">INVENTAIRE / {len(parts):02d} PIÈCES</span>
          <h2>{basename}</h2></div></div>
        <div class="parts" role="group" aria-label="Tous les gabarits à la même échelle">{_inventory(instance)}</div>
        <p class="component-note" aria-live="polite" data-default="{feedback}">{feedback}</p>
      </section>
    </main><script>{script}</script></body></html>"""
