"""Render the offline topology and per-flow evidence tables."""

import html
import json
import re
from pathlib import Path

W, H, GX, GY, PAD = 196, 54, 92, 22, 16
STAGES = json.loads(Path(__file__).with_name("status.json").read_text(encoding="utf-8"))
esc = html.escape


def tone(state):
    label = (state or "Unknown").lower()
    for stage, words in STAGES.items():
        if any(word.lower() in label for word in words):
            if stage == "reviewing":
                return "review"
            if stage in ("building", "planned"):
                return "plan"
            break
    return "done"


def width(s, px):
    return sum(px if ord(c) > 0x2E7F else px * 0.54 for c in s)


def fit(s, px, limit):
    while width(s, px) > limit and px > 10.5:
        px -= 0.5
    if width(s, px) > limit:
        while s and width(s + "…", px) > limit:
            s = s[:-1]
        s += "…"
    return s, px


def layers(edges):
    ids = list(dict.fromkeys(x for e in edges for x in (e["a"], e["b"])))
    depth = {i: 0 for i in ids}
    for _ in ids:  # longest path; the pass count bounds a cycle
        for e in edges:
            if depth[e["b"]] < depth[e["a"]] + 1 <= len(ids):
                depth[e["b"]] = depth[e["a"]] + 1
    cols = [[i for i in ids if depth[i] == d] for d in range(max(depth.values()) + 1)]
    for d in range(1, len(cols)):  # order by the mean row of what feeds each node
        row = {i: r for r, i in enumerate(cols[d - 1])}

        def key(i):
            p = [row[e["a"]] for e in edges if e["b"] == i and e["a"] in row]
            return sum(p) / len(p) if p else 1e9

        cols[d] = sorted(cols[d], key=key)
    return cols


def diagram(edges, node, used):
    cols = layers(edges)
    tall = max(len(c) for c in cols)
    height = tall * H + (tall - 1) * GY + PAD * 2
    total = len(cols) * W + (len(cols) - 1) * GX + PAD * 2
    pos = {}
    for d, col in enumerate(cols):
        top = (height - (len(col) * H + (len(col) - 1) * GY)) / 2
        for r, i in enumerate(col):
            pos[i] = (PAD + d * (W + GX), top + r * (H + GY))
    out = [
        f'<svg viewBox="0 0 {total} {height}" width="{total}" height="{height}" role="img">'
    ]
    marks = []
    for n, e in enumerate(edges, 1):
        (ax, ay), (bx, by) = pos[e["a"]], pos[e["b"]]
        back = bx <= ax
        x1, y1, x2, y2 = (
            (ax + W, ay + H / 2, bx, by + H / 2)
            if not back
            else (ax + W / 2, ay + H, bx + W / 2, by + H)
        )
        mid = (x1 + x2) / 2
        c = (
            (mid, y1, mid, y2)
            if not back
            else (x1, max(y1, y2) + 46, x2, max(y1, y2) + 46)
        )
        cls = tone(e.get("meta", {}).get("state", ""))
        out.append(
            f'<path class="e {cls}" d="M{x1:.1f},{y1:.1f} C{c[0]:.1f},{c[1]:.1f} {c[2]:.1f},{c[3]:.1f} {x2 - (0 if back else 7):.1f},{y2:.1f}" marker-end="url(#a-{cls})"/>'
        )
        for t in (0.5, 0.34, 0.66, 0.24, 0.76):
            u = 1 - t
            px = u**3 * x1 + 3 * u * u * t * c[0] + 3 * u * t * t * c[2] + t**3 * x2
            py = u**3 * y1 + 3 * u * u * t * c[1] + 3 * u * t * t * c[3] + t**3 * y2
            if all(abs(px - qx) > 24 or abs(py - qy) > 20 for qx, qy in marks):
                break
        marks.append((px, py))
        out.append(
            f'<g class="m {cls}"><circle cx="{px:.1f}" cy="{py:.1f}" r="10"/><text x="{px:.1f}" y="{py + 4:.1f}">{n}</text></g>'
        )
    for i, (x, y) in pos.items():
        nd = node[i]
        name, px = fit(nd["name"], 13.5, W - 22)
        zone, _ = fit(nd.get("meta", {}).get("zone", nd["kind"]), 11, W - 22)
        cls = "n " + tone(nd["status"]) + (" shared" if used[i] > 1 else "")
        out.append(
            f'<g class="{cls}"><rect x="{x}" y="{y}" width="{W}" height="{H}" rx="9"/>'
            f'<text class="nm" x="{x + 11}" y="{y + 23}" font-size="{px}">{esc(name)}</text>'
            f'<text class="zn" x="{x + 11}" y="{y + 41}">{esc(zone)}</text></g>'
        )
    return "".join(out) + "</svg>"


FLOWC = [
    "#3b6fd4",
    "#0b8f86",
    "#b4610f",
    "#8a4fc7",
    "#c2405a",
    "#8f9a1c",
    "#1f9fd0",
    "#8a94a3",
]
G, CW, CH, TS, FPAD, FHEAD, FGAP = 10, 120, 120, 40, 10, 30, 40
GLYPH = {  # 24x24 line drawings, one per kind of part
    "svc": '<path d="M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9z"/><path d="M12 8.2l3.3 1.9v3.8L12 15.8l-3.3-1.9v-3.8z"/>',
    "job": '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M10 8.5l6 3.5-6 3.5z"/>',
    "bucket": '<path d="M4.6 6.5l1.9 12.8h11l1.9-12.8"/><ellipse cx="12" cy="6.3" rx="7.4" ry="2.1"/>',
    "table": '<rect x="3.5" y="5" width="17" height="14" rx="1.5"/><path d="M3.5 10h17M3.5 14.5h17M9.5 10v9M15 10v9"/>',
    "db": '<ellipse cx="12" cy="6" rx="7" ry="2.5"/><path d="M5 6v12c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5V6M5 12c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5"/>',
    "cache": '<rect x="4" y="5.5" width="16" height="13" rx="1.5"/><path d="M13 7.8l-3.2 4.4h4.4L11 16.6"/>',
    "graph": '<circle cx="6" cy="7" r="2.3"/><circle cx="18" cy="8" r="2.3"/><circle cx="11" cy="18" r="2.3"/><path d="M8.3 7.2l7.4.6M6.9 9.1l3.2 6.8M16.7 9.9l-4.4 6.2"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l5.5 5.5"/>',
    "queue": '<path d="M3 7.5c3-3 6 3 9 0s6 3 9 0M3 12.5c3-3 6 3 9 0s6 3 9 0M3 17.5c3-3 6 3 9 0s6 3 9 0"/>',
    "llm": '<path d="M12 3l2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2z"/>',
    "ext": '<rect x="5" y="3.5" width="14" height="17" rx="1.5"/><path d="M8.5 8h7M8.5 12h7M8.5 16h4"/>',
}
KIND = [
    ("Queue", "queue", "#c7317b"),
    ("Search", "search", "#8650d8"),
    ("Graph", "graph", "#3d63d2"),
    ("Cache", "cache", "#3d63d2"),
    ("DB", "db", "#3d63d2"),
    ("Storage", "bucket", "#5f8f1e"),
    ("Data", "table", "#d8552b"),
    ("Job", "job", "#d8552b"),
    ("LLM", "llm", "#0f9d8a"),
    ("External", "ext", "#5b6b7d"),
]


def wrap(s, px, limit):
    lines, cur = [], ""
    for t in s.split(" "):
        if cur and width(cur + " " + t, px) > limit:
            lines.append(cur)
            cur = t
        else:
            cur = (cur + " " + t).strip()
    lines.append(cur)
    if len(lines) > 2:
        lines = [lines[0], " ".join(lines[1:])]
    return [fit(x, px, limit)[0] for x in lines]


def plan(g, hint):
    """The tree of frames to draw: the hand-made one when there is one, then a frame per boundary for the rest."""
    live = {n["id"]: n.get("meta", {}) for n in g["nodes"]}
    seen = set()

    stale = False

    def clean(it, boundary):
        nonlocal stale
        tone = it.get("tone")
        if tone in ("vpc", "subnet", "account"):
            key = "scope" if tone == "account" else tone
            boundary = {**boundary, key: it.get(key, it.get("zone"))}
        if "rows" not in it:
            return {**it, "items": [clean(x, boundary) for x in it.get("items", [])]}
        rows = []
        for r in it["rows"]:
            row = []
            for ident in r:
                if ident not in live or ident in seen:
                    row.append(None)
                    continue
                meta = live[ident]
                # A layout describes positions. It must not invent or override placement.
                if any(meta.get(k) != v for k, v in boundary.items()) or any(
                    meta.get(k) and k not in boundary for k in ("vpc", "subnet")
                ):
                    stale = True
                    row.append(None)
                    continue
                seen.add(ident)
                row.append(ident)
            rows.append(row)
        return {**it, "rows": rows}

    tree = clean(hint, {}) if hint else None
    if stale or not seen:
        # Rebuild all boundaries together so a moved node cannot create a duplicate VPC.
        tree = None
        seen.clear()

    def chunk(ids):
        return [ids[k : k + 3] for k in range(0, len(ids), 3)]

    vpcs = {n.get("meta", {}).get("vpc") for n in g["nodes"]}
    groups = {}  # account -> VPC (or the place outside one) -> subnet -> ids; parts with no account go by boundary
    for n in g["nodes"]:
        if n["id"] in seen:
            continue
        m = n.get("meta", {})
        top = m.get("scope") or ("Network" if m.get("vpc") or m.get("subnet") else "")
        mid = (
            (m.get("vpc") or m.get("zone") or "Placement unknown")
            if top
            else m.get("zone") or "Unknown boundary"
        )
        groups.setdefault(top, {}).setdefault(mid, {}).setdefault(
            m.get("subnet", "") if top else "", []
        ).append(n["id"])

    def frame(name, subs, tone):
        if list(subs) == [""]:
            return {"zone": name, "tone": tone, "rows": chunk(subs[""])}
        return {
            "zone": name,
            "tone": tone,
            "dir": "row",
            "items": [
                {"zone": k, "tone": "subnet", "rows": chunk(v)}
                if k
                else {"rows": chunk(v)}
                for k, v in subs.items()
            ],
        }

    tops = []
    for top, mids in groups.items():
        inner = [
            frame(name, subs, "vpc" if top and name in vpcs else "zone")
            for name, subs in mids.items()
        ]
        tops += (
            [{"zone": top, "tone": "account", "dir": "row", "items": inner}]
            if top
            else inner
        )
    rest, line, used = [], [], 0
    for it in tops:
        measure(it)
        if line and used + it["w"] > 1240:
            rest.append({"dir": "row", "items": line})
            line, used = [], 0
        line.append(it)
        used += it["w"] + FGAP
    if line:
        rest.append({"dir": "row", "items": line})
    return {"dir": "col", "items": ([tree] if tree else []) + rest}


def measure(it):
    if "rows" in it:
        it["w"] = max(len(r) for r in it["rows"]) * CW + FPAD * 2
        it["h"] = FHEAD + len(it["rows"]) * CH + FPAD
    else:
        for x in it["items"]:
            measure(x)
        ws, hs, gap = (
            [x["w"] for x in it["items"]],
            [x["h"] for x in it["items"]],
            FGAP * max(len(it["items"]) - 1, 0),
        )
        it["w"], it["h"] = (
            (sum(ws) + gap, max(hs, default=0))
            if it.get("dir") == "row"
            else (max(ws, default=0), sum(hs) + gap)
        )
        if "zone" in it:
            it["w"] += FPAD * 2
            it["h"] += FHEAD + FPAD
    if it.get("zone"):
        it["w"] = max(
            it["w"], int(-(-(width(it["zone"], 12) + 24) // G)) * G
        )  # room for the frame's own name


def place(it, x, y, pos, frames):
    if it.get("zone"):
        frames.append((x, y, it["w"], it["h"], it["zone"], it.get("tone", "zone")))
    if "rows" in it:
        for r, row in enumerate(it["rows"]):
            for c, i in enumerate(row):
                if i:
                    pos[i] = (
                        x + FPAD + c * CW + (CW - TS) // 2,
                        y + FHEAD + r * CH + 10,
                    )
        return
    w, h = it["w"], it["h"]
    if "zone" in it:
        x += FPAD
        y += FHEAD
        w -= FPAD * 2
        h -= FHEAD + FPAD
    for ch in it["items"]:
        slack = (
            (h - ch["h"] if it.get("dir") == "row" else w - ch["w"])
            if it.get("align") == "center"
            else 0
        )
        off = slack // 2 // G * G
        place(
            ch,
            x + (0 if it.get("dir") == "row" else off),
            y + (off if it.get("dir") == "row" else 0),
            pos,
            frames,
        )
        if it.get("dir") == "row":
            x += ch["w"] + FGAP
        else:
            y += ch["h"] + FGAP


def layout_for(src):
    """Only the newest revision may use the mutable family layout."""
    path = Path(src)
    side = path.with_suffix(".layout.json")
    match = re.fullmatch(r"(.+)-v(\d+)", path.stem)
    if not side.exists() and match and path.parent.is_dir():
        family, rev = match.groups()
        versions = re.compile(re.escape(family) + r"-v(\d+)\.json")
        for sibling in path.parent.iterdir():
            other = versions.fullmatch(sibling.name)
            if other and int(other[1]) > int(rev):
                return None
        side = path.with_name(family + ".layout.json")
    return json.loads(side.read_text(encoding="utf-8")) if side.is_file() else None


def overall(g, node, flows, hint=None):
    """Every flow on one architecture drawing: parts as icons inside their boundary frames,
    connections as right-angled lines that a grid search threads between the icons."""
    import heapq

    edges = [e for e in g["edges"] if e["a"] != e["b"]]
    tree = plan(g, hint)
    measure(tree)
    pos, frames = {}, []
    place(tree, 20, 20, pos, frames)
    tw, th = tree["w"] + 40, tree["h"] + 40
    nx, ny = tw // G, th // G
    fl = {name: k for k, name in enumerate(flows)}

    def of(e):
        return fl[e.get("meta", {}).get("flow", "Unassigned")]

    label = {}
    for i, (x, y) in pos.items():
        lines = wrap(node[i]["name"], 12, CW - 24)
        if tone(node[i]["status"]) != "done":
            lines.extend(wrap(node[i]["status"], 11, CW - 24))
        label[i] = lines
    wall = [[False] * nx for _ in range(ny)]
    soft = [[0.0] * nx for _ in range(ny)]

    def cells(x0, y0, x1, y1):
        for gy in range(max(0, int(y0 // G)), min(ny, int((y1 - 0.01) // G) + 1)):
            for gx in range(max(0, int(x0 // G)), min(nx, int((x1 - 0.01) // G) + 1)):
                yield gx, gy

    for i, (x, y) in pos.items():
        lw = max(width(s, 12) for s in label[i]) + 8
        for box in (
            (x, y, x + TS, y + TS),
            (
                x + TS / 2 - lw / 2,
                y + TS,
                x + TS / 2 + lw / 2,
                y + TS + 6 + 14 * len(label[i]),
            ),
        ):
            for gx, gy in cells(*box):
                wall[gy][gx] = True
    for gy in range(ny):
        for gx in range(nx):
            if not wall[gy][gx] and any(
                wall[b][a]
                for a in range(max(gx - 1, 0), min(gx + 2, nx))
                for b in range(max(gy - 1, 0), min(gy + 2, ny))
            ):
                soft[gy][gx] = 4
    for x, y, w, h, z, _ in frames:
        for box in (
            (x, y, x + w, y + 1),
            (x, y + h - 1, x + w, y + h),
            (x, y, x + 1, y + h),
            (x + w - 1, y, x + w, y + h),
        ):
            for gx, gy in cells(*box):
                soft[gy][gx] += 3
        for gx, gy in cells(x + 6, y + 4, x + 14 + width(z, 12), y + 24):
            soft[gy][gx] += 40
    DX, DY = (1, 0, -1, 0), (0, 1, 0, -1)

    def ports(
        i,
    ):  # (cell, direction leaving the icon, extra cost, point on the icon's edge)
        x, y = pos[i]
        gx, gy = x // G, y // G
        out = []
        for k in range(4):
            off = 0 if k in (1, 2) else 1.5
            out.append((gx - 1, gy + k, 2, off, (x, y + k * G + G / 2)))
            out.append((gx + 4, gy + k, 0, off, (x + TS, y + k * G + G / 2)))
            out.append((gx + k, gy - 1, 3, off + 1, (x + k * G + G / 2, y)))
        return [
            p for p in out if 0 <= p[0] < nx and 0 <= p[1] < ny and not wall[p[1]][p[0]]
        ]

    use = {}  # (gx, gy, horizontal?) -> the connections drawn through it

    def step(gx, gy, d, key):
        hz = d % 2 == 0
        c = 1 + soft[gy][gx]
        same = use.get((gx, gy, hz), ())
        if same:
            c += 26
        if use.get((gx, gy, not hz)):
            c += 3
        for s in (-1, 1):  # keep a clear lane beside a line going the same way
            other = use.get((gx + (0 if hz else s), gy + (s if hz else 0), hz), ())
            if any(
                not (k[0] == key[0] and (k[1] == key[1] or k[2] == key[2]))
                for k in other
            ):
                c += 2
        return c

    def search(e):
        key = (of(e), e["a"], e["b"])
        goal = {}
        for gx, gy, d, off, pt in ports(e["b"]):
            goal[gx, gy] = ((d + 2) % 4, off, pt)
        gl = list(goal)

        def est(gx, gy):
            return min(abs(gx - a) + abs(gy - b) for a, b in gl) * 0.5

        heap, best, came, start = [], {}, {}, {}
        for gx, gy, d, off, pt in ports(e["a"]):
            c = off + step(gx, gy, d, key)
            s = (gx, gy, d)
            if c < best.get(s, 1e18):
                best[s] = c
                start[s] = pt
                heapq.heappush(heap, (c + est(gx, gy), c, s))
        while heap:
            _, c, s = heapq.heappop(heap)
            if c > best.get(s, 1e18):
                continue
            gx, gy, d = s
            if d == 9:
                break
            if (gx, gy) in goal:
                inward, off, _ = goal[gx, gy]
                t = (gx, gy, 9)
                c2 = c + off + (0 if d == inward else 4)
                if c2 < best.get(t, 1e18):
                    best[t] = c2
                    came[t] = s
                    heapq.heappush(heap, (c2, c2, t))
            for d2 in range(4):
                if d2 == (d + 2) % 4:
                    continue
                ax, ay = gx + DX[d2], gy + DY[d2]
                if not (0 <= ax < nx and 0 <= ay < ny) or wall[ay][ax]:
                    continue
                c2 = c + step(ax, ay, d2, key) + (0 if d2 == d else 4)
                t = (ax, ay, d2)
                if c2 < best.get(t, 1e18):
                    best[t] = c2
                    came[t] = s
                    heapq.heappush(heap, (c2 + est(ax, ay), c2, t))
        else:
            (ax, ay), (bx, by) = pos[e["a"]], pos[e["b"]]
            return [(ax + TS / 2, ay + TS / 2), (bx + TS / 2, by + TS / 2)]
        path, t = [], came[s]
        end = goal[t[0], t[1]][2]
        while t in came:
            path.append(t)
            t = came[t]
        path.append(t)
        path.reverse()
        for k, (gx, gy, d) in enumerate(path):
            if k:
                use.setdefault((gx, gy, d % 2 == 0), []).append(key)
                use.setdefault((path[k - 1][0], path[k - 1][1], d % 2 == 0), []).append(
                    key
                )
            else:
                use.setdefault((gx, gy, d % 2 == 0), []).append(key)
        return (
            [start[path[0]]]
            + [(gx * G + G / 2, gy * G + G / 2) for gx, gy, _ in path]
            + [end]
        )

    def draw(pts):
        keep = [pts[0]]
        for p, q in zip(pts[1:], pts[2:] + [None]):
            a = keep[-1]
            if q is None or (a[0] - p[0]) * (p[1] - q[1]) != (a[1] - p[1]) * (
                p[0] - q[0]
            ):
                keep.append(p)
        d = f"M{keep[0][0]:.1f},{keep[0][1]:.1f}"
        for a, p, q in zip(keep, keep[1:], keep[2:]):
            r = min(
                6,
                (abs(p[0] - a[0]) + abs(p[1] - a[1])) / 2,
                (abs(q[0] - p[0]) + abs(q[1] - p[1])) / 2,
            )

            def u(m, n):
                return (
                    m[0] + (n[0] - m[0]) * r / (abs(n[0] - m[0]) + abs(n[1] - m[1])),
                    m[1] + (n[1] - m[1]) * r / (abs(n[0] - m[0]) + abs(n[1] - m[1])),
                )

            s, t = u(p, a), u(p, q)
            d += f" L{s[0]:.1f},{s[1]:.1f} Q{p[0]:.1f},{p[1]:.1f} {t[0]:.1f},{t[1]:.1f}"
        return d + f" L{keep[-1][0]:.1f},{keep[-1][1]:.1f}"

    out = []
    for x, y, w, h, z, kind in frames:
        out.append(
            f'<g class="t-{esc(kind)}"><rect class="fr" x="{x}" y="{y}" width="{w}" height="{h}" rx="4"/><text class="ft" x="{x + 10}" y="{y + 19}">{esc(z)}</text></g>'
        )

    def far(e):
        return abs(pos[e["a"]][0] - pos[e["b"]][0]) + abs(
            pos[e["a"]][1] - pos[e["b"]][1]
        )

    for e in sorted((e for e in edges if e["a"] in pos and e["b"] in pos), key=far):
        m, k = e.get("meta", {}), of(e)
        tip = (
            f"{node[e['a']]['name']} → {node[e['b']]['name']} · {e['kind']}"
            + (f" · {m['state']}" if m.get("state") else "")
            + (f" · {m['payload']}" if m.get("payload") else "")
        )
        d = draw(search(e))
        out.append(f'<path class="bridge" data-e="{e["id"]}" d="{d}"/>')
        out.append(
            f'<path class="e fl{k} {tone(m.get("state", ""))}" style="stroke:{FLOWC[k % len(FLOWC)]}" d="{d}" data-e="{e["id"]}" data-a="{e["a"]}" data-b="{e["b"]}" marker-end="url(#f-{k % len(FLOWC)})"/>'
        )
        out.append(
            f'<path class="hit" d="{d}" data-e="{e["id"]}" data-a="{e["a"]}" data-b="{e["b"]}"><title>{esc(tip)}</title></path>'
        )
    for i, (x, y) in pos.items():
        nd = node[i]
        glyph, color = next(
            ((gl, c) for word, gl, c in KIND if word in nd["kind"]), ("svc", "#e07a10")
        )
        plain = tone(nd["status"]) == "done"
        mine = " ".join(sorted({f"fl{of(e)}" for e in edges if i in (e["a"], e["b"])}))
        text = "".join(
            f'<text class="{"ps" if not plain and j == len(label[i]) - 1 else "nm"}" x="{x + TS / 2}" y="{y + TS + 16 + j * 14}">{esc(s)}</text>'
            for j, s in enumerate(label[i])
        )
        tile = f'fill="var(--card)" stroke="{color}" stroke-width="1.6"' + (
            "" if plain else ' stroke-dasharray="4 3"'
        )
        out.append(
            f'<g class="q {mine}" data-id="{i}"><rect x="{x}" y="{y}" width="{TS}" height="{TS}" rx="6" {tile}/>'
            f'<g class="gl" transform="translate({x + 8},{y + 8})" stroke="{color}">{GLYPH[glyph]}</g>{text}'
            f"<title>{esc(nd['name'])} · {esc(nd['kind'])} · {esc(nd['status'])}</title></g>"
        )
    picks = "".join(
        f'<button data-flow="{esc(name)}"><i style="background:{FLOWC[k % len(FLOWC)]}"></i>{esc(name)}</button>'
        for name, k in fl.items()
    )
    return f"""<section class="map">
<nav id="modes" aria-label="Views">
<button data-mode="all">All</button><button data-mode="network">Network</button>
<button data-mode="data">Data</button><button data-mode="agent">Agent</button>
<button data-mode="security">Security</button><button data-mode="pending">Open questions</button>
<button data-mode="diff">Changes</button>
<select id="state" aria-label="Connection status"><option value="">All statuses</option></select>
</nav>
<div class="picks"><button data-flow="">All flows</button>{picks}</div>
<div class="workspace"><div id="canvas">
<svg id="scene" viewBox="0 0 {tw} {th}" aria-label="Project architecture">{"".join(out)}</svg>
<div class="tools"><button id="minus" aria-label="Zoom out">−</button><output id="scale"></output>
<button id="plus" aria-label="Zoom in">＋</button><button id="fit">Fit</button>
<button id="reset">Reset</button></div>
</div><aside id="details" aria-label="Details"></aside></div></section>"""


def build_page(g, previous, src):
    hint = layout_for(src)
    node = {n["id"]: n for n in g["nodes"]}
    flows = {}
    for e in g["edges"]:
        flows.setdefault(e.get("meta", {}).get("flow", "Unassigned"), []).append(e)
    used = {
        i: sum(any(i in (e["a"], e["b"]) for e in es) for es in flows.values())
        for i in node
    }
    folder = Path(__file__).parent
    style = (folder / "explorer.css").read_text(encoding="utf-8")
    script = (
        (folder / "explorer.js")
        .read_text(encoding="utf-8")
        .replace("__STAGES__", json.dumps(STAGES))
    )
    payload = json.dumps([g, previous], ensure_ascii=False).replace("<", r"\u003c")
    body = []
    for k, (flow, edges) in enumerate(flows.items(), 1):
        rows = []
        for n, e in enumerate(edges, 1):
            m = e.get("meta", {})
            state = m.get("state", "")
            what = " · ".join(
                x
                for x in (
                    m.get("phase"),
                    m.get("payload"),
                    m.get("control"),
                    m.get("protocol"),
                    m.get("port"),
                )
                if x
            )
            change = (
                f"Before {esc(m.get('before', 'Unknown'))} → After {esc(m.get('after', 'Unknown'))}"
                if m.get("before") or m.get("after")
                else ""
            )
            rows.append(
                f'<tr class="{tone(state)}"><td class="no">{n}</td><td>{esc(node[e["a"]]["name"])} → {esc(node[e["b"]]["name"])}</td>'
                f'<td>{esc(e["kind"])}</td><td><span class="st">{esc(state or "—")}</span></td><td>{esc(what)}</td>'
                f'<td class="ck">{change}{"<br>" if change and m.get("check") else ""}{esc(m.get("check", ""))}</td><td class="src">{esc(m.get("source", ""))}</td></tr>'
            )
        body.append(
            f"<section><h2><span>{k:02d}</span>{esc(flow)}<small>Connections {len(edges)}</small></h2>"
            f'<div class="scroll">{diagram(edges, node, used)}</div>'
            '<div class="scroll"><table><thead><tr><th>No.</th><th>Route</th><th>Type</th><th>Status</th><th>Phase and payload</th><th>Open questions</th><th>Source</th></tr></thead>'
            f"<tbody>{''.join(rows)}</tbody></table></div></section>"
        )
    defs = "".join(
        f'<marker id="f-{k}" viewBox="0 0 8 8" refX="7.5" refY="4" markerWidth="9" markerHeight="9" markerUnits="userSpaceOnUse" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="{c}"/></marker>'
        for k, c in enumerate(FLOWC)
    ) + "".join(
        f'<marker id="a-{c}" viewBox="0 0 8 8" refX="1" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path class="ah {c}" d="M0,0 L8,4 L0,8 z"/></marker>'
        for c in ("done", "plan", "review")
    )
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(g["title"])} · v{g["rev"]}</title><style>
:root{{--bg:#f7f8fa;--card:#fff;--ink:#1c2430;--sub:#5d6978;--line:#dde2e8;--done:#5b6b7d;--plan:#0b7a75;--review:#b4610f;--tint:#eef7f6;--zone:#fafbfc;--fline:#b4bdc9;--subnet:#e8f5f3}}
@media(prefers-color-scheme:dark){{:root{{--bg:#14181d;--card:#1c2229;--ink:#e6eaef;--sub:#98a4b3;--line:#2e3742;--done:#93a1b3;--plan:#4fc3bb;--review:#e0a25c;--tint:#1d2b2c;--zone:#181d23;--fline:#3c4755;--subnet:#1a2b2a}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 -apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif}}
.q{{transition:opacity .15s}}.q text{{font-size:12px;text-anchor:middle;fill:var(--ink)}}.q .ps{{fill:var(--plan);font-size:10.5px;font-weight:600}}
.gl{{fill:none;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}}.fr{{fill:var(--zone);stroke:var(--fline);stroke-width:1.2}}.ft{{fill:var(--sub);font-size:12px;font-weight:600}}.t-account .fr{{fill:none;stroke:#c7317b}}.t-account .ft{{fill:#c7317b}}.t-vpc .fr{{fill:var(--card);stroke:#8650d8}}.t-vpc .ft{{fill:#8650d8}}.t-subnet .fr{{fill:var(--subnet);stroke:none}}.t-subnet .ft{{fill:#0b8f86}}
.q,.hit{{cursor:pointer}}.hit{{fill:none;stroke:transparent;stroke-width:12;pointer-events:stroke}}.map svg .off{{opacity:.05!important;pointer-events:none}}
main{{max-width:1340px;margin:0 auto;padding:28px 20px 60px}}h1{{font-size:22px;margin:0 0 4px}}.meta{{color:var(--sub);margin:0 0 14px}}
.legend{{display:flex;flex-wrap:wrap;gap:6px 18px;color:var(--sub);font-size:12.5px;margin-bottom:8px}}.legend i{{display:inline-block;width:26px;border-top:2px solid;vertical-align:middle;margin-right:6px}}
.legend .done{{border-color:var(--done)}}.legend .plan{{border-color:var(--plan);border-top-style:dashed}}.legend .review{{border-color:var(--review);border-top-style:dashed}}
section{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin-top:16px}}
h2{{font-size:16px;margin:0 0 10px;display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 8px}}h2 span{{color:var(--sub);font-weight:500}}h2 small{{color:var(--sub);font-weight:400;font-size:12px}}
.scroll{{overflow-x:auto}}svg{{display:block;margin:4px 0 12px}}
.e{{fill:none;stroke-width:1.6}}.e.done{{stroke:var(--done)}}.e.plan{{stroke:var(--plan);stroke-dasharray:6 4}}.e.review{{stroke:var(--review);stroke-dasharray:3 4}}
.ah.done{{fill:var(--done)}}.ah.plan{{fill:var(--plan)}}.ah.review{{fill:var(--review)}}
.m circle{{fill:var(--card);stroke-width:1.4}}.m.done circle{{stroke:var(--done)}}.m.plan circle{{stroke:var(--plan)}}.m.review circle{{stroke:var(--review)}}
.m text{{font-size:11px;text-anchor:middle;fill:var(--ink);font-weight:600}}
.n rect{{fill:var(--card);stroke:var(--line);stroke-width:1.2}}.n.shared rect{{fill:var(--tint)}}.n.plan rect,.n.review rect{{stroke:var(--plan);stroke-dasharray:5 4}}
.nm{{fill:var(--ink);font-weight:600}}.zn{{fill:var(--sub);font-size:11px}}
table{{border-collapse:collapse;width:100%;min-width:860px;font-size:13px}}th,td{{text-align:left;vertical-align:top;padding:7px 9px;border-top:1px solid var(--line)}}
th{{color:var(--sub);font-weight:500;font-size:12px;border-top:0;white-space:nowrap}}td.no{{width:44px;font-weight:600}}td:nth-child(2){{white-space:nowrap}}
.st{{white-space:nowrap}}tr.plan .st{{color:var(--plan);font-weight:600}}tr.review .st{{color:var(--review);font-weight:600}}.ck{{color:var(--review)}}.src{{color:var(--sub);font-size:12px}}
@media print{{section{{break-inside:avoid}}body{{background:#fff}}}}
{style}</style></head><body><svg width="0" height="0" style="position:absolute"><defs>{defs}</defs></svg><main>
<h1>{esc(g["title"])} · v{g["rev"]}</h1>
<p class="meta">Components {len(node)} · Connections {len(g["edges"])}　|　Based on project sources. No live traffic data.</p>
{overall(g, node, flows, hint)}
{"".join(body)}
</main><script id="graphs" type="application/json">{payload}</script><script>{script}</script></body></html>"""
    return page
