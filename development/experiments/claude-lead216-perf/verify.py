#!/usr/bin/env python3
"""Static verification for client-render-fast-paths: upstream pins, exact-line diff, plan, 214 package, collisions."""
import hashlib, json, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PKG = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.214"
ZIP_SHA = {"Client": "e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b",
           "Server": "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd"}
FILES = {
    "amendments-client.toml": {
        "up": "46708e35c59c5883215daaa48226990c1b08fac468732cc4a453fb332ba831a4",
        "new": "3a28ba8670d4cb785a64534c0c43f3d9216a54fa0dad6c621e31c4dbc09cdeba",
        "edits": {"fast_lanterns": ("false", "true"), "fast_hooks": ("false", "true")}},
    "supplementaries-client.toml": {
        "up": "6e80b6be5f121f6aefb4438502d5e9ab006d6b10503292757ddf0f1a7dbdc1d6",
        "new": "c6440a9f07a04c5a4a5c787a405c1fee3799c4e3d11cecf084ca47774b857640",
        "edits": {"fast_buntings": ("false", "true")}},
}
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}


def sha(b): return hashlib.sha256(b).hexdigest()


def main():
    fails = []
    for z, h in ZIP_SHA.items():
        p = PKG / f"ATM10-Expanded-{z}.zip"
        if not p.exists() or sha(p.read_bytes()) != h: fails.append(f"214 {z} zip hash mismatch")
    zs = {z: zipfile.ZipFile(PKG / f"ATM10-Expanded-{z}.zip").namelist() for z in ZIP_SHA}
    for z, names in zs.items():
        for n in names:
            if re.search(r"(amendments|supplementaries)-client\.toml$", n): fails.append(f"{z} 214 package already ships {n}")
    plan = json.loads((HERE / "proposed-plan.json").read_text())
    if plan["parent"] != PARENT: fails.append("parent mismatch")
    ovs = {o["destination"]: o for o in plan["components"]["client-render-fast-paths"]["overlays"]}
    for name, spec in FILES.items():
        ups = [ROOT / "downloads/All-the-Mods-10-8.6/overrides/config" / name, ROOT / "downloads/ServerFiles-8.6/config" / name]
        for u in ups:
            if sha(u.read_bytes()) != spec["up"]: fails.append(f"upstream pin mismatch {u}")
        up = ups[0].read_bytes(); ours = (HERE / "config" / name).read_bytes()
        if sha(ours) != spec["new"]: fails.append(f"{name} hash")
        ul, ol = up.split(b"\n"), ours.split(b"\n")
        if len(ul) != len(ol): fails.append(f"{name} line count")
        diffs = [(a, b) for a, b in zip(ul, ol) if a != b]
        expect = []
        for k, (o, n) in spec["edits"].items():
            expect.append((f"\t{k} = {o}".encode().rstrip() , f"\t{k} = {n}".encode()))
        got = sorted((a.rstrip(b"\r").lstrip(b"\t").split(b" = ")[0].decode(), b.rstrip(b"\r").split(b" = ")[1].decode()) for a, b in diffs)
        want = sorted((k, n) for k, (o, n) in spec["edits"].items())
        if got != want: fails.append(f"{name} diff {got} != {want}")
        if any(not b.endswith(b"\r") for _, b in diffs): fails.append(f"{name} CRLF not preserved")
        o = ovs.get("config/" + name)
        if not o or o["sha256"] != spec["new"] or o["upstream_sha256"] != spec["up"] or "side" in o: fails.append(f"{name} plan mismatch")
    cdir = ROOT / "development/packaging/candidates"
    for p in sorted(cdir.glob("*.json")):
        t = p.read_text(encoding="utf-8")
        if re.search(r"amendments-client|supplementaries-client", t): fails.append(f"destination referenced in {p.name}")
    print(json.dumps({"failures": fails, "new": {k: v["new"] for k, v in FILES.items()}}, indent=1))
    return 1 if fails else 0


sys.exit(main())
