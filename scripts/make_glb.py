"""Build small flat-shaded GLB models from primitives (for MyWebAR). No AI, no 3D app.

Usage:
  python -X utf8 make_glb.py --spec model.json --out media/webar/plant.glb
  python -X utf8 make_glb.py --demo plant --out plant.glb        (built-in demos: plant, solids)

Spec (JSON):
  {"name": "plant", "parts": [
     {"name": "stem",  "shape": "cylinder", "r": 0.06, "h": 1.0, "pos": [0, 0.5, 0], "color": "#3A8F3A"},
     {"name": "leaf1", "shape": "sphere", "r": 0.25, "scale": [1, 0.35, 0.6], "pos": [0.25, 0.8, 0], "rot": [0, 0, -20], "color": "#5BBF4A"},
     {"name": "root",  "shape": "cone", "r": 0.15, "h": 0.4, "pos": [0, -0.2, 0], "rot": [180, 0, 0], "color": "#8B5A2B"}]}
Shapes: box (w,h,d) · cylinder (r,h,seg) · cone (r,h,seg) · pyramid (w,h,sides=4) · prism (r,h,sides) ·
        sphere (r,seg) · plane (w,d).  pos in metres, rot in degrees (X, Y, Z order), optional scale [x,y,z].
Every part is its own named node (MyWebAR/three.js can find it by name). Faces are flat-shaded so each face reads clearly.
"""
import argparse
import json
import math
import struct
import sys
from pathlib import Path


def hex_rgba(h):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return [lin(r), lin(g), lin(b), 1.0]


def ring(r, y, n, phase=0.0):
    return [(r * math.cos(phase + 2 * math.pi * i / n), y, r * math.sin(phase + 2 * math.pi * i / n)) for i in range(n)]


def shape_faces(p):
    """Return a list of polygons (each a list of (x,y,z), counter-clockwise seen from outside)."""
    s = p["shape"]
    if s == "box":
        w, h, d = p.get("w", 1) / 2, p.get("h", 1) / 2, p.get("d", 1) / 2
        v = [(-w, -h, -d), (w, -h, -d), (w, h, -d), (-w, h, -d), (-w, -h, d), (w, -h, d), (w, h, d), (-w, h, d)]
        idx = [(4, 5, 6, 7), (1, 0, 3, 2), (0, 4, 7, 3), (5, 1, 2, 6), (3, 7, 6, 2), (0, 1, 5, 4)]
        return [[v[i] for i in f] for f in idx]
    if s == "plane":
        w, d = p.get("w", 1) / 2, p.get("d", 1) / 2
        return [[(-w, 0, d), (w, 0, d), (w, 0, -d), (-w, 0, -d)]]
    if s in ("cylinder", "prism"):
        n = p.get("sides", p.get("seg", 32 if s == "cylinder" else 6))
        r, h = p.get("r", 0.5), p.get("h", 1)
        bot, top = ring(r, -h / 2, n), ring(r, h / 2, n)
        faces = [[bot[i], bot[(i + 1) % n], top[(i + 1) % n], top[i]][::-1] for i in range(n)]
        faces.append(top[::-1])
        faces.append(bot)
        return faces
    if s in ("cone", "pyramid"):
        n = p.get("sides", p.get("seg", 32 if s == "cone" else 4))
        h = p.get("h", 1)
        r = p.get("r", p.get("w", 1) / math.sqrt(2) if s == "pyramid" else 0.5)
        base = ring(r, -h / 2, n, math.pi / 4 if s == "pyramid" and n == 4 else 0.0)
        apex = (0, h / 2, 0)
        faces = [[base[(i + 1) % n], base[i], apex] for i in range(n)]
        faces.append(base)
        return faces
    if s == "sphere":
        seg = p.get("seg", 24)
        r = p.get("r", 0.5)
        rows = seg // 2
        pts = [[(r * math.sin(math.pi * j / rows) * math.cos(2 * math.pi * i / seg), r * math.cos(math.pi * j / rows),
                 r * math.sin(math.pi * j / rows) * math.sin(2 * math.pi * i / seg)) for i in range(seg)] for j in range(rows + 1)]
        faces = []
        for j in range(rows):
            for i in range(seg):
                a, b, c, d = pts[j][i], pts[j][(i + 1) % seg], pts[j + 1][(i + 1) % seg], pts[j + 1][i]
                faces.append([a, b, c, d] if j not in (0, rows - 1) else ([a, c, d] if j == 0 else [a, b, c]))
        return faces
    raise SystemExit(f"unknown shape: {s}")


def transform(pt, p):
    x, y, z = pt
    sx, sy, sz = p.get("scale", [1, 1, 1])
    x, y, z = x * sx, y * sy, z * sz
    rx, ry, rz = (math.radians(a) for a in p.get("rot", [0, 0, 0]))
    y, z = y * math.cos(rx) - z * math.sin(rx), y * math.sin(rx) + z * math.cos(rx)
    x, z = x * math.cos(ry) + z * math.sin(ry), -x * math.sin(ry) + z * math.cos(ry)
    x, y = x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz)
    return (x, y, z)


def normal(a, b, c):
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    L = math.sqrt(sum(k * k for k in n)) or 1.0
    return [k / L for k in n]


def build(spec):
    bin_parts, views, accessors, meshes, nodes, materials = [], [], [], [], [], []
    offset = 0

    def add_view(data, target):
        nonlocal offset
        pad = (-len(data)) % 4
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data), "target": target})
        bin_parts.append(data + b"\0" * pad)
        offset += len(data) + pad
        return len(views) - 1

    for p in spec["parts"]:
        polys = [[transform(v, p) for v in f] for f in shape_faces(p)]
        pos, nor, ind = [], [], []
        for f in polys:
            n = normal(f[0], f[1], f[2])
            base = len(pos)
            pos += f
            nor += [n] * len(f)
            for k in range(1, len(f) - 1):
                ind += [base, base + k, base + k + 1]
        off = p.get("pos", [0, 0, 0])
        pos = [(v[0], v[1], v[2]) for v in pos]
        pb = b"".join(struct.pack("<3f", *v) for v in pos)
        nb = b"".join(struct.pack("<3f", *v) for v in nor)
        ib = b"".join(struct.pack("<I", i) for i in ind)
        mn = [min(v[i] for v in pos) for i in range(3)]
        mx = [max(v[i] for v in pos) for i in range(3)]
        vp, vn, vi = add_view(pb, 34962), add_view(nb, 34962), add_view(ib, 34963)
        accessors += [
            {"bufferView": vp, "componentType": 5126, "count": len(pos), "type": "VEC3", "min": mn, "max": mx},
            {"bufferView": vn, "componentType": 5126, "count": len(nor), "type": "VEC3"},
            {"bufferView": vi, "componentType": 5125, "count": len(ind), "type": "SCALAR"},
        ]
        a0 = len(accessors) - 3
        materials.append({"name": p.get("name", "part") + "_mat",
                          "pbrMetallicRoughness": {"baseColorFactor": hex_rgba(p.get("color", "#CCCCCC")),
                                                   "metallicFactor": 0.0, "roughnessFactor": 0.8}})
        meshes.append({"name": p.get("name", "part"),
                       "primitives": [{"attributes": {"POSITION": a0, "NORMAL": a0 + 1}, "indices": a0 + 2,
                                       "material": len(materials) - 1}]})
        nodes.append({"name": p.get("name", f"part_{len(nodes)}"), "mesh": len(meshes) - 1, "translation": off})

    root = {"name": spec.get("name", "model"), "children": list(range(len(nodes)))}
    nodes.append(root)
    gltf = {"asset": {"version": "2.0", "generator": "tcit419 make_glb"}, "scene": 0,
            "scenes": [{"nodes": [len(nodes) - 1]}], "nodes": nodes, "meshes": meshes, "materials": materials,
            "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": offset}]}
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * ((-len(js)) % 4)
    binary = b"".join(bin_parts)
    total = 12 + 8 + len(js) + 8 + len(binary)
    return (struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js
            + struct.pack("<II", len(binary), 0x004E4942) + binary)


DEMOS = {
    "plant": {"name": "plant", "parts": [
        {"name": "pot", "shape": "cylinder", "r": 0.22, "h": 0.25, "pos": [0, 0.125, 0], "color": "#C2703D"},
        {"name": "soil", "shape": "cylinder", "r": 0.2, "h": 0.02, "pos": [0, 0.25, 0], "color": "#5A3B22"},
        {"name": "stem", "shape": "cylinder", "r": 0.03, "h": 0.6, "seg": 12, "pos": [0, 0.55, 0], "color": "#3A8F3A"},
        {"name": "leaf_left", "shape": "sphere", "r": 0.16, "scale": [1, 0.25, 0.55], "rot": [0, 0, 25], "pos": [-0.15, 0.6, 0], "color": "#5BBF4A"},
        {"name": "leaf_right", "shape": "sphere", "r": 0.16, "scale": [1, 0.25, 0.55], "rot": [0, 0, -25], "pos": [0.15, 0.7, 0], "color": "#5BBF4A"},
        {"name": "flower", "shape": "sphere", "r": 0.1, "pos": [0, 0.9, 0], "color": "#F2C230"},
        {"name": "root", "shape": "cone", "r": 0.08, "h": 0.2, "seg": 12, "rot": [180, 0, 0], "pos": [0, 0.13, 0], "color": "#8B5A2B"}]},
    "solids": {"name": "solids", "parts": [
        {"name": "cube", "shape": "box", "w": 0.4, "h": 0.4, "d": 0.4, "pos": [-0.9, 0.2, 0], "color": "#2F7BEF"},
        {"name": "pyramid", "shape": "pyramid", "w": 0.45, "h": 0.45, "pos": [-0.3, 0.225, 0], "color": "#E06100"},
        {"name": "cylinder", "shape": "cylinder", "r": 0.2, "h": 0.45, "pos": [0.3, 0.225, 0], "color": "#2E8B57"},
        {"name": "cone", "shape": "cone", "r": 0.22, "h": 0.45, "pos": [0.9, 0.225, 0], "color": "#E0245E"}]},
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec")
    ap.add_argument("--demo", choices=sorted(DEMOS))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if not a.spec and not a.demo:
        sys.exit("give --spec <file.json> or --demo")
    spec = DEMOS[a.demo] if a.demo else json.loads(Path(a.spec).read_text(encoding="utf-8-sig"))
    data = build(spec)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    kb = len(data) / 1024
    print(f"{out}  {kb:.1f} KB  parts={len(spec['parts'])}")
    if kb > 1024:
        print("WARNING: larger than 1 MB; lower 'seg' values")
    print("OK")


if __name__ == "__main__":
    main()
