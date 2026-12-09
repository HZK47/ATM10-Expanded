#!/usr/bin/env python3
"""Static verification for the boss capture guard against Integrated.214 and the pinned upstream jars."""
import hashlib, json, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PK = "config/openloader/packs/atmx_boss_capture_guard"
CAND = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.214"
SF = ROOT / "downloads/ServerFiles-8.6"
PINS = {
    "SERVER214": ("a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd", CAND / "ATM10-Expanded-Server.zip"),
    "CLIENT214": ("e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b", CAND / "ATM10-Expanded-Client.zip"),
    "ARS": ("f2cf7ea99cf4cb3db1aa4e02c9ef3cdc8aff6ee65eb992f7b560e99741c0b904", SF / "mods/ars_nouveau-1.21.1-5.13.5.jar"),
    "JDT": ("6e5f7dd7091cc271fee66b0df62bde2250e8b52397b51dd911f79c088eb22d2f", SF / "mods/justdirethings-1.5.7.jar"),
    "SBP": ("a1b865474155922e3a9e83fc02aa32db968d43d35b2ef31b1fc50537f8536bf5", SF / "mods/sophisticatedbackpacks-1.21.1-3.26.21.2249.jar"),
    "SUPP": ("84c06d5ab1a5dc205f62b489d0914f23808633b39b6ac94f9c3e3ba0c2e2f265", SF / "mods/supplementaries-1.21.1-4.1.1-neoforge.jar"),
    "CEI": ("0230b4dfa5af59bc91aef6a26f13165aeeec7026969ce39c823fc3d198e2241d", SF / "mods/create-enchantment-industry-2.5.4b.jar"),
    "TAGSJS": ("900e37efe3d245548be546742d6a7717453d60a542c8d29cecc098a7e757ce83", SF / "kubejs/server_scripts/Tweaks/tags.js"),
}
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
REQUIRES = {"ars_nouveau": "5.13.5", "create_enchantment_industry": "2.5.4b", "justdirethings": "1.5.7",
            "sophisticatedbackpacks": "3.26.21", "supplementaries": "1.21.1-4.1.1"}


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def jar_has(jar, cls, needle):
    return needle.encode() in zipfile.ZipFile(jar).read(cls)


def main():
    f = []
    for k, (h, p) in PINS.items():
        if sha(p) != h: f.append(f"pin mismatch {k}")
    P = {k: v[1] for k, v in PINS.items()}
    # consumers: each route reads the common tag in bytecode
    if not jar_has(P["JDT"], "com/direwolf20/justdirethings/common/entities/CreatureCatcherEntity.class", "CAPTURING_NOT_SUPPORTED"): f.append("JDT catcher does not read c:capturing_not_supported")
    if not jar_has(P["SBP"], "net/p3pp3rf1y/sophisticatedbackpacks/upgrades/mobcatcher/MobCatcherHandler.class", "CAPTURING_NOT_SUPPORTED"): f.append("SBP catcher")
    if not jar_has(P["CEI"], "plus/dragons/createenchantmentindustry/integration/apothic_enchanting/common/contraptions/actors/enderWovenBag/CaptureEntityBehaviour.class", "CAPTURING_NOT_SUPPORTED"): f.append("CEI bag")
    ars = zipfile.ZipFile(P["ARS"])
    jb = json.loads(ars.read("data/ars_nouveau/tags/entity_types/jar_blacklist.json") if "data/ars_nouveau/tags/entity_types/jar_blacklist.json" in ars.namelist() else ars.read("data/ars_nouveau/tags/entity_type/jar_blacklist.json"))["values"]
    if "#c:capturing_not_supported" not in jb: f.append("Ars jar_blacklist no longer lists c:capturing_not_supported")
    if "#c:bosses" in jb: f.append("Ars jar_blacklist already lists bosses")
    rm = ars.read("com/hollingsworth/arsnouveau/common/ritual/RitualMobCapture.class")
    if b"JAR_BLACKLIST" not in rm or b"BOSSES" in rm: f.append("RitualMobCapture shape")
    sp = zipfile.ZipFile(P["SUPP"])
    cb = json.dumps(json.loads(sp.read("data/supplementaries/tags/entity_type/capture_blacklist.json")))
    if "#c:capturing_not_supported" not in cb: f.append("Supplementaries capture_blacklist")
    # upstream common tag is not already carrying bosses anywhere in the shipped jars
    for j in (SF / "mods").glob("*.jar"):
        try: zf = zipfile.ZipFile(j)
        except Exception: continue
        n = "data/c/tags/entity_type/capturing_not_supported.json"
        if n in zf.namelist() and "#c:bosses" in zf.read(n).decode("utf8", "ignore"): f.append(f"{j.name} already adds #c:bosses")
    # overlay content
    if json.loads((HERE / PK / "pack.mcmeta").read_text())["pack"]["pack_format"] != 48: f.append("pack_format")
    d = json.loads((HERE / PK / "data/c/tags/entity_type/capturing_not_supported.json").read_text())
    if d != {"replace": False, "values": ["#c:bosses"]}: f.append("tag content")
    # plan
    plan = json.loads((HERE / "proposed-plan.json").read_text())
    if plan["parent"] != PARENT: f.append("parent")
    comp = plan["components"]["boss-capture-guard"]
    if comp["requires"] != REQUIRES or "depends_on" in comp: f.append("requires")
    dests = []
    for o in comp["overlays"]:
        dests.append(o["destination"])
        if not (ROOT / o["source"]).is_file() or "side" in o or "upstream_sha256" in o: f.append(f"overlay fields {o['destination']}")
        if not (ROOT / o["source"]).resolve().is_relative_to(HERE): f.append("source outside component")
    for k in REQUIRES:
        ref = json.loads((ROOT / "reference/mods" / f"{k}.json").read_text())
        if REQUIRES[k] not in [r["version"] for r in ref["providers"]]: f.append(f"reference/mods lacks {k} {REQUIRES[k]}")
    # collisions with shipped 214 archives (overlay may not already own the tag or pack)
    for k in ("SERVER214", "CLIENT214"):
        names = zipfile.ZipFile(P[k]).namelist()
        for dst in dests:
            if any(n.endswith(dst) for n in names): f.append(f"{k} already ships {dst}")
        if any(n.endswith("tags/entity_type/capturing_not_supported.json") or "atmx_boss_capture_guard" in n for n in names): f.append(f"{k} owns c:capturing_not_supported or guard pack")
    rc = json.loads((ROOT / "reference/audits/integrated-development-candidate-214.json").read_text())
    if "boss-capture-guard" in rc["components"]: f.append("already selected in 214")
    for p in (ROOT / "development/packaging/candidates").glob("*.json"):
        t = p.read_text(encoding="utf-8")
        if "atmx_boss_capture_guard" in t or "capturing_not_supported" in t: f.append(f"plan collision {p.name}")
    # ATM kubejs jank_blacklist already carries c:bosses (evidence for routes reported safe)
    js = (SF / "kubejs/server_scripts/Tweaks/tags.js").read_text(encoding="utf-8")
    for need in ["'#c:bosses',", "mob_grinding_utils:no_swab", "industrialforegoing:mob_duplicator_blacklist", "oritech:spawner_blacklist", "neovitae:deny_imprisonment", "apothic_spawners:blacklisted_from_spawners", "enderio:spawner_blacklist", "ars_additions:source_spawner_denylist"]:
        if need not in js: f.append(f"tags.js lacks {need}")
    if "capturing_not_supported', '#c:bosses" in js: f.append("tags.js already adds bosses to capturing_not_supported")
    print(json.dumps({"failures": f, "destinations": dests}, indent=1))
    return 1 if f else 0


sys.exit(main())
