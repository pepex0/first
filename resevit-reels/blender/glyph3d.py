"""Raised 3D glyphs for the app icons, built from SVG path data (24x24 icon grid).

No add-ons needed: a small SVG path parser samples M/L/H/V/C/S/Q/A/Z into points,
then each sub-path becomes a POLY curve with a round bevel (= a soft, raised stroke).
"""
import bpy, math, re

GLYPHS = {
    "phone": [("path", "M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z")],
    "wa": [("path", "M3 21l1.65-4.5A8.5 8.5 0 1 1 8 20.1L3 21z"),
           ("path", "M9 9.5c.5 2 2.5 4 4.5 4.5l1-1.2 1.8.8c-.3 1-1 1.6-2 1.6-3 0-6-3-6-6 0-1 .6-1.7 1.6-2l.8 1.8L9 9.5z")],
    "ig": [("rrect", (3, 3, 18, 18, 5)), ("circle", (12, 12, 4)), ("dot", (17.5, 6.5, 1.15))],
    "ms": [("path", "M12 2.5C6.5 2.5 2.5 6.5 2.5 11.5c0 2.8 1.3 5.2 3.4 6.8V22l3.3-1.8c.9.3 1.8.4 2.8.4 5.5 0 9.5-4 9.5-9.1S17.5 2.5 12 2.5z"),
           ("polyline_bold", [(6.6, 14), (10, 10.4), (12.6, 12.4), (16.9, 8.9)])],
    "mail": [("rrect", (2, 4, 20, 16, 2)), ("polyline", [(22, 6), (12, 13), (2, 6)])],
    "check": [("polyline_bold", [(20, 6), (9, 17), (4, 12)])],
    "logo": [("svgbox100", "M14 22 H58 a18 18 0 0 1 0 36 H36"), ("svgbox100", "M30 22 V84"), ("svgbox100", "M52 58 L74 84")],
}


def _tok(d):
    return re.findall(r"[A-Za-z]|-?(?:\d+\.\d*|\.\d+|\d+)(?:e-?\d+)?", d)


def _arc(p0, rx, ry, phi, large, sweep, p1, n=24):
    x1, y1 = p0; x2, y2 = p1
    if rx == 0 or ry == 0:
        return [p1]
    cp, sp = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p, y1p = cp * dx + sp * dy, -sp * dx + cp * dy
    rx, ry = abs(rx), abs(ry)
    lam = (x1p ** 2) / rx ** 2 + (y1p ** 2) / ry ** 2
    if lam > 1:
        rx *= math.sqrt(lam); ry *= math.sqrt(lam)
    num = rx ** 2 * ry ** 2 - rx ** 2 * y1p ** 2 - ry ** 2 * x1p ** 2
    den = rx ** 2 * y1p ** 2 + ry ** 2 * x1p ** 2
    co = math.sqrt(max(0, num / den)) if den else 0
    if large == sweep:
        co = -co
    cxp, cyp = co * rx * y1p / ry, -co * ry * x1p / rx
    cx, cy = cp * cxp - sp * cyp + (x1 + x2) / 2, sp * cxp + cp * cyp + (y1 + y2) / 2
    def ang(u, v):
        a = math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])
        return a
    t1 = ang((1, 0), ((x1p - cxp) / rx, (y1p - cyp) / ry))
    dt = ang(((x1p - cxp) / rx, (y1p - cyp) / ry), ((-x1p - cxp) / rx, (-y1p - cyp) / ry))
    if not sweep and dt > 0:
        dt -= 2 * math.pi
    elif sweep and dt < 0:
        dt += 2 * math.pi
    pts = []
    for i in range(1, n + 1):
        t = t1 + dt * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cp * x - sp * y + cx, sp * x + cp * y + cy))
    return pts


def parse_path(d):
    """Returns list of (points, closed)."""
    toks = _tok(d); i = 0; cmd = None
    cur = (0.0, 0.0); start = cur; last_c = None
    subs = []; pts = []
    def num():
        nonlocal i
        v = float(toks[i]); i += 1; return v
    while i < len(toks):
        if re.match(r"[A-Za-z]", toks[i]):
            cmd = toks[i]; i += 1
        rel = cmd.islower(); C = cmd.upper()
        ox, oy = (cur if rel else (0, 0))
        if C == "M":
            if pts: subs.append((pts, False))
            cur = (ox + num(), oy + num()); start = cur; pts = [cur]
            cmd = "l" if rel else "L"
        elif C == "L":
            cur = (ox + num(), oy + num()); pts.append(cur)
        elif C == "H":
            cur = ((cur[0] if rel else 0) + num(), cur[1]); pts.append(cur)
        elif C == "V":
            cur = (cur[0], (cur[1] if rel else 0) + num()); pts.append(cur)
        elif C in "CS":
            if C == "C":
                c1 = (ox + num(), oy + num())
            else:
                c1 = (2 * cur[0] - last_c[0], 2 * cur[1] - last_c[1]) if last_c else cur
            c2 = (ox + num(), oy + num()); p = (ox + num(), oy + num())
            for k in range(1, 13):
                t = k / 12; u = 1 - t
                pts.append((u ** 3 * cur[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t ** 3 * p[0],
                            u ** 3 * cur[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t ** 3 * p[1]))
            last_c = c2; cur = p
            continue
        elif C == "Q":
            c1 = (ox + num(), oy + num()); p = (ox + num(), oy + num())
            for k in range(1, 11):
                t = k / 10; u = 1 - t
                pts.append((u * u * cur[0] + 2 * u * t * c1[0] + t * t * p[0], u * u * cur[1] + 2 * u * t * c1[1] + t * t * p[1]))
            cur = p
        elif C == "A":
            rx, ry, phi, la, sw = num(), num(), num(), num(), num()
            p = (ox + num(), oy + num())
            pts += _arc(cur, rx, ry, phi, int(la), int(sw), p); cur = p
        elif C == "Z":
            subs.append((pts, True)); pts = []; cur = start
        last_c = None if C not in "CS" else last_c
    if pts:
        subs.append((pts, False))
    return subs


def _rrect(x, y, w, h, r, n=10):
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _circle(cx, cy, r, n=48):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def build_glyph(name, kind, size, y_front, mat, stroke=1.25, grid=24.0):
    """Raised white glyph as round-beveled curves. size = glyph extent in BU, y_front = icon front surface.
    Returns the main glyph object; bold parts become a child object with a thicker bevel."""
    main = _build(name, kind, size, y_front, mat, stroke, grid, bold=False)
    if any(el == "polyline_bold" for el, _ in GLYPHS[kind]):
        b = _build(name + "_bold", kind, size, y_front, mat, stroke * 1.55, grid, bold=True)
        b.parent = main
    return main


def _build(name, kind, size, y_front, mat, stroke, grid, bold):
    s = size / grid
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = stroke * s
    cu.bevel_resolution = 6
    cu.use_fill_caps = True
    subs = []
    for el, data in GLYPHS[kind]:
        if (el == "polyline_bold") != bold:
            continue
        if el == "polyline_bold":
            subs.append((data, False))
        elif el == "path":
            subs += parse_path(data)
        elif el == "svgbox100":
            subs += [([(x * 0.24, y * 0.24) for x, y in p], c) for p, c in parse_path(data)]
        elif el == "rrect":
            subs.append((_rrect(*data), True))
        elif el == "circle":
            subs.append((_circle(*data), True))
        elif el == "polyline":
            subs.append((data, False))
        elif el == "dot":
            cx, cy, r = data
            subs.append((_circle(cx, cy, r * 0.35, 16), True))
    for pts, closed in subs:
        # drop duplicate consecutive points
        clean = [pts[0]] + [p for a, p in zip(pts, pts[1:]) if (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2 > 1e-6]
        if closed and len(clean) > 2 and (clean[0][0] - clean[-1][0]) ** 2 + (clean[0][1] - clean[-1][1]) ** 2 < 1e-6:
            clean = clean[:-1]
        sp = cu.splines.new("POLY")
        sp.points.add(len(clean) - 1)
        for p, (x, y) in zip(sp.points, clean):
            p.co = ((x - grid / 2) * s, y_front, -(y - grid / 2) * s, 1)
        sp.use_cyclic_u = closed
        sp.use_smooth = True
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    cu.materials.append(mat)
    return ob
