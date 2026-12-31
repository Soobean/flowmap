"""Validate a v2 map and produce a standalone HTML/JSON pair. No external calls."""

import argparse
from copy import deepcopy
import hashlib
import html
from view import STAGES, build_page
import json
import math
from pathlib import Path
import re


def check(ok, message):
    if not ok:
        raise ValueError(message)


def text(x, limit):
    return isinstance(x, str) and len(x.encode("utf-16-le")) <= 2 * limit


def parse(path, raw=None):
    def unique(pairs):
        data = dict(pairs)
        check(len(data) == len(pairs), "Duplicate JSON key")
        return data

    return json.loads(
        (path.read_bytes() if raw is None else raw).decode("utf-8-sig"),
        object_pairs_hook=unique,
    )


def load(path):
    return validate(parse(path))


def validate(obj):
    check(
        isinstance(obj, dict)
        and set(obj) == set("version title seq rev nodes edges log".split()),
        "Unexpected map fields",
    )
    check(obj["version"] == 2 and text(obj["title"], 80), "Expected a Flowmap v2 title")
    for k in ("rev", "seq"):
        check(type(obj[k]) is int and 0 <= obj[k] <= 99999999, "Bad counter")
    check(
        isinstance(obj["log"], list)
        and len(obj["log"]) <= 35
        and all(text(v, 600) for v in obj["log"]),
        "Bad log",
    )
    limits = dict(
        vpc=48,
        subnet=48,
        scope=20,
        placement=96,
        zone=60,
        role=100,
        source=160,
        flow=50,
        protocol=35,
        port=25,
        payload=80,
        control=120,
        phase=50,
        state=26,
        reason=260,
        before=140,
        after=140,
        check=180,
    )
    ids, names, pairs = set(), set(), set()
    for key, prefix, limit in [("nodes", "n", 90), ("edges", "e", 240)]:
        check(isinstance(obj[key], list) and len(obj[key]) <= limit, "Map too large")
        for item in obj[key]:
            check(isinstance(item, dict), f"Invalid {key} entry")
            meta = item.get("meta", {})
            check(
                isinstance(meta, dict)
                and all(k in limits and text(v, limits[k]) for k, v in meta.items()),
                "Bad metadata",
            )
            if prefix == "n" and meta.get("scope") == "Managed":
                check(
                    not any(meta.get(k, "").strip() for k in ("vpc", "subnet")),
                    "Conflicting managed placement",
                )
            ident = item["id"]
            check(
                re.fullmatch(prefix + r"[1-9][0-9]{0,7}", ident)
                and ident not in ids
                and int(ident[1:]) <= obj["seq"],
                "Invalid ID or sequence",
            )
            ids.add(ident)
            check(text(item["kind"], 15 if prefix == "n" else 10), "Bad kind")
            if prefix == "n":
                required = {"id", "kind", "name", "status", "note"}
                check(
                    (set(item) - {"meta"}) in (required, required | {"x", "y"}),
                    "Invalid node fields",
                )
                name = re.sub(r"\s+", "", item["name"]).casefold()
                check(
                    name and name not in names and text(item["name"], 50),
                    "Invalid or duplicate name",
                )
                names.add(name)
                check(
                    text(item["note"], 2000) and text(item["status"], 26),
                    "Bad node text",
                )
                for k in ("x", "y"):
                    v = item.get(k, 0)
                    check(
                        type(v) in (float, int) and math.isfinite(v) and 0 <= v < 50000,
                        "Bad coordinates",
                    )
            else:
                check(
                    (set(item) - {"meta"}) == {"id", "a", "b", "kind"},
                    "Invalid edge fields",
                )
                a, b = item["a"], item["b"]
                pair = (a, b, item["kind"])
                check(
                    a != b
                    and all(x in ids and x.startswith("n") for x in (a, b))
                    and pair not in pairs,
                    "Invalid or duplicate edge",
                )
                pairs.add(pair)
    return obj


def items(g):
    return {i["id"]: i for i in g["nodes"] + g["edges"]}


def apply_patch(base, patch):
    """Merge explicit ID-based edits without inferring deletions or relationships."""
    check(
        isinstance(patch, dict)
        and set(patch) <= {"rev", "seq", "title", "add", "update", "remove"},
        "Invalid patch fields",
    )
    for k in ("rev", "seq"):
        check(
            type(patch.get(k)) is int and patch[k] == base[k],
            "Patch is for another revision or sequence",
        )
    added, edits, removed = (
        patch.get("add", []),
        patch.get("update", {}),
        patch.get("remove", []),
    )
    check(
        isinstance(added, list)
        and isinstance(edits, dict)
        and isinstance(removed, list),
        "Invalid patch operations",
    )
    result = deepcopy(base)
    if "title" in patch:
        result["title"] = patch["title"]
    index = items(result)
    check(
        all(isinstance(k, str) and k in index for k in removed)
        and len(set(removed)) == len(removed),
        "Invalid removal",
    )
    check(
        set(edits) <= set(index) and not set(edits).intersection(removed),
        "Unknown or removed update target",
    )
    for ident, fields in edits.items():
        check(
            isinstance(fields, dict)
            and fields
            and not {"id", "a", "b"}.intersection(fields),
            "Use remove and add for new endpoints",
        )
        obj = index[ident]
        for field, value in fields.items():
            if field == "meta":
                check(
                    isinstance(value, dict) and value,
                    "Specify individual metadata changes",
                )
                meta = obj.setdefault("meta", {})
                for key, val in value.items():
                    if val is None:
                        check(key in meta, "Missing metadata key")
                        del meta[key]
                    else:
                        meta[key] = val
                if not meta:
                    del obj["meta"]
            elif field in ("x", "y") and value is None:
                obj.pop(field, None)
            else:
                obj[field] = value
    for kind in ("nodes", "edges"):
        result[kind] = [obj for obj in result[kind] if obj["id"] not in removed]
    for obj in added:
        check(
            isinstance(obj, dict) and isinstance(obj.get("id"), str), "Missing added ID"
        )
        ident = obj["id"]
        check(
            re.fullmatch(r"[ne][1-9][0-9]{0,7}", ident)
            and int(ident[1:]) == result["seq"] + 1,
            "Allocate the next ID in sequence",
        )
        result["seq"] += 1
        result["nodes" if ident.startswith("n") else "edges"].append(obj)
    return validate(result)


def comparison(before, after):
    # Embed only topology, state and placement. Never copy old notes or evidence.
    def describe(index, key):
        item = index.get(key)
        if not item:
            return ""
        meta = item.get("meta", {})
        if key.startswith("n"):
            parts = [
                item["name"],
                item["kind"],
                item["status"],
                meta.get("vpc") or meta.get("scope"),
                meta.get("subnet"),
            ]
        else:
            parts = [
                index[item["a"]]["name"] + " → " + index[item["b"]]["name"],
                item["kind"],
                meta.get("flow"),
                meta.get("state"),
            ]
        return " · ".join(x for x in parts if x)

    rows = []
    for key in sorted(before.keys() | after.keys(), key=lambda x: int(x[1:])):
        if before.get(key) == after.get(key):
            continue
        left, right = describe(before, key), describe(after, key)
        action = (
            "Added"
            if key not in before
            else "Removed"
            if key not in after
            else "Changed"
        )
        if left == right:
            right += " · Details changed"
        rows.append(dict(id=key, action=action, before=left, after=right))
    return rows


def embedded(raw):
    return raw.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", type=Path)
    parser.add_argument("stem", nargs="?")
    parser.add_argument(
        "--next",
        action="store_true",
        help="Publish the next version alongside --base for live viewers",
    )
    parser.add_argument("--base", type=Path)
    parser.add_argument(
        "--patch", action="store_true", help="Apply an ID-based change set to --base"
    )
    args = parser.parse_args()
    check(not args.patch or args.base, "A patch requires --base")
    check(bool(args.stem) != args.next, "Specify either an output stem or --next")
    check(not args.next or args.base, "--next requires --base")
    base_bytes = args.base.read_bytes() if args.base else None
    base = (
        validate(parse(args.base, base_bytes))
        if args.base
        else dict(nodes=[], edges=[], seq=0, rev=0, title="", log=[])
    )
    if args.next:
        check(args.base.suffix.lower() == ".json", "Choose a base JSON file")
        stem = args.base.stem
        suffix = f"-v{base['rev']}"
        if stem.endswith(suffix) and len(stem) > len(suffix):
            stem = stem[: -len(suffix)]
        args.stem = str(args.base.with_name(f"{stem}-v{base['rev'] + 1}"))
    g = apply_patch(base, parse(args.candidate)) if args.patch else load(args.candidate)
    before, after = items(base), items(g)
    check(
        g["seq"] >= base["seq"] and g["rev"] == base["rev"] and g["log"] == base["log"],
        "Stale revision or history",
    )
    added = after.keys() - before.keys()
    check(all(int(i[1:]) > base["seq"] for i in added), "Reused ID")
    removed = before.keys() - after.keys()
    changed = {k for k in before.keys() & after.keys() if before[k] != after[k]}
    check(added or removed or changed or g["title"] != base["title"], "No changes")
    for label, group, index in [
        ("Removed", removed, before),
        ("Added", added, after),
        ("Changed", changed, after),
    ]:
        for key in sorted(group):
            o = index[key]
            print(
                label,
                key,
                o["name"]
                if key.startswith("n")
                else index[o["a"]]["name"]
                + " → "
                + index[o["b"]]["name"]
                + " · "
                + o["kind"],
            )
    if g["title"] != base["title"]:
        print("Map title", g["title"])
    check(g["rev"] < 99999999, "Revision limit reached")
    g["rev"] += 1
    g["log"] = (
        base["log"]
        + [
            f"v{g['rev']} · Added {len(added)} / Removed {len(removed)} / Changed {len(changed)}"
            + (" / Renamed" if args.base and g["title"] != base["title"] else "")
        ]
    )[-35:]
    raw = json.dumps(g, ensure_ascii=False, indent=2, allow_nan=False)
    template = (Path(__file__).resolve().parents[1] / "assets/viewer.html").read_text(
        encoding="utf-8"
    )
    template = template.replace("__STAGES__", json.dumps(STAGES))
    check(template.count("__FLOWMAP_JSON__") == 1, "Bad viewer template")
    delta = comparison(before, after) if args.base else []
    if args.base and g["title"] != base["title"]:
        delta.append(
            dict(id="", action="Map renamed", before=base["title"], after=g["title"])
        )
    prefix, suffix = template.split("__FLOWMAP_JSON__")
    link = dict(
        file=Path(args.stem + ".json").name,
        sha=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
        base=args.base.name if args.base else None,
        parent=hashlib.sha256(base_bytes).hexdigest() if args.base else None,
    )
    link_slot = 'id="flowmap-link">{}'
    check(prefix.count(link_slot) == 1, "Missing live map data slot")
    prefix = prefix.replace(
        link_slot, 'id="flowmap-link">' + embedded(json.dumps(link, ensure_ascii=False))
    )
    marker = 'id="flowmap-delta">[]'
    check(prefix.count(marker) == 1, "Missing comparison data slot")
    prefix = prefix.replace(
        marker, 'id="flowmap-delta">' + embedded(json.dumps(delta, ensure_ascii=False))
    )
    rendered = prefix + embedded(raw) + suffix
    explorer = build_page(g, base if args.base else None, Path(args.stem + ".json"))
    rendered = rendered.replace(
        "<!--FLOWMAP_EXPLORER-->", html.escape(explorer, quote=True), 1
    )
    paths = [Path(args.stem + s) for s in (".json", ".html")]
    check(not any(p.exists() for p in paths), "Use a fresh output stem")
    paths[0].parent.mkdir(parents=True, exist_ok=True)
    created = []
    try:
        # The JSON is the last file a live viewer needs to see.
        for path, content in [(paths[1], rendered), (paths[0], raw)]:
            with path.open("x", encoding="utf-8", newline="") as out:
                created.append(path)
                out.write(content)
    except OSError:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    for path in paths:
        print(path)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as e:
        raise SystemExit(str(e))
