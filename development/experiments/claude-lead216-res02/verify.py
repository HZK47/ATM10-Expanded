#!/usr/bin/env python3
"""Static RES-02 verification: five Arc Furnace plate recoveries (tin, zinc, platinum, osmium, uranium).
Proves every plate producer in the pinned jars costs >= 1 ingot-equivalent per plate (no positive loop)."""
import glob, hashlib, json, os, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PKG = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.215"
ZIPS = {"Client": "a62504cb0ca37b52b94c83ac48688f9ef9700001d9831ff4a0772f2db621a750",
        "Server": "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6"}
JARS = {
    "alltheores-3.2.0_neoforge_1.21.1.jar": "7de4018f8475874347bd8dc5b7551cad80c31446de8daae7c86aee5480f9c80a",
    "ImmersiveEngineering-1.21.1-12.4.2-194.jar": "45942985a4a4aebf265b8e22a0c54a96208637471f36f2532ff5d4911322debc",
    "Modern-Industrialization-2.5.12.jar": "56f59a5a4481c98d44fa1c582e577b7324e43788227cab5ba66b5b17eeab5262",
    "productivemetalworks-1.21.1-1.15.1.jar": "100132424f9659b76fd1326a8f0068a58b91d6d94351d47484b5b9cee394e812",
    "railcraft-reborn-1.21.1-1.2.17.jar": "84259653468625c06ef46e0ef837afc87a0af4cd96fd9b10f8cd8da5b4830d9e",
    "embers-reignited-1.21.1-1.5.9.jar": "65b07f81563a6bc3c6435d3296bc4b0ab96d6a739b3a3dceb384e2d281e82685",
    "NuclearCraft-1.21.1-1.3.14.jar": "d8ba2eb634f87179341c7183f7dfac75d463d84d5ca7c0189e9d600cc72d1a2f",
    "createaddition-1.7.2.jar": "71e9c3ac39089e72c1e47a129a44e41eb55efc9534eecfdead8da8fb64313414",
    "create-1.21.1-6.0.10.jar": "ef87fe5709f1ba1f5b8bb20a2925b5afb4669e178fd6d8bf10c167759eefe37a",
    "mekmm-1.21.1-1.4.2.jar": "f019b2d47d4dd6dfd72f066bb86b1572aa9089ac530221ef2b2ff136218f3c53",
}
UPSTREAM = {"tin": "0b41bd0e190aa22658f9ed7f9d871a37692d89c7fafefffaa50a45ced1a0955a",
            "zinc": "a162ff2b2a194cfb91176091a9f63b967c8a760266d4a6be8cc34672d351b30f",
            "platinum": "4c708e564f86ecd484d4fb81a3b819a5fd9cf6bebdc4864e87db93fb6c0bb386",
            "osmium": "5f0bb75c6120fa05615086a9c459aee2f3237d18b6dd0b8a4e35d0f0f792127e",
            "uranium": "994ff0e7a742c10966a6a12b3a07bf589247572764e8a8b8710614bf6e7d6d2b"}
NEW = {"tin": "9e36c82afd2bc2f9325cc045daf8b4d4040e2b72805730c3f9bcc882b5150fbe",
       "zinc": "5a1b4c88f2dc21d212445e8c26b132bd5733907942acd22e8938a5ccf65d3b0a",
       "platinum": "6975c0219d8c114aa29bd5ab3fab20cdecfcac5e3af246835d881f4295b4b08a",
       "osmium": "4df294bda959afe8d8a4fc63b6a5c460cc043b9c6d049db075638e381f2e0511",
       "uranium": "72b01deb2edffb798d0480a0b93b58afbb264a24671a7495c09d25bb37b34126"}
KEY = "claude-lead216-res02"
REL = "kubejs/data/alltheores/recipe/arcfurnace/{}/from_plate.json"


def sha(b): return hashlib.sha256(b).hexdigest()


def find_jars():
    cands = {}
    for p in glob.glob(str(ROOT / "testing/*/mods/*.jar")) + glob.glob(str(ROOT / "testing/*/*/mods/*.jar")):
        cands.setdefault(os.path.basename(p), []).append(p)
    out = {}
    for n, h in JARS.items():
        for p in cands.get(n, []):
            if sha(Path(p).read_bytes()) == h: out[n] = zipfile.ZipFile(p); break
    return out


def ing_value(x):
    """Ingot-equivalents of one ingredient/fluid object (None if unknown)."""
    if "tag" in x and x["tag"].startswith("c:ingots/"): return 1
    if "item" in x and x["item"].endswith("_double_ingot"): return 2
    if "item" in x and x["item"].endswith("_ingot"): return 1
    if "fluid" in x or ("tag" in x and x["tag"].startswith("c:molten_")): return x.get("amount", 0) / 90
    return None


def cost(j, plate_ok):
    """Return (ingot-equivalents consumed per plate produced) or None when not a recognized producer."""
    t = j["type"]
    def res(v):
        v = v if isinstance(v, dict) else v[0]
        return v.get("count", v.get("amount", 1)), v
    if t == "immersiveengineering:metal_press":
        return 1 / res(j["result"])[0] * ing_value(j["input"])
    if t in ("create:pressing",):
        return ing_value(j["ingredients"][0]) / res(j["results"][0])[0]
    if t == "mekmm:stamper":
        return ing_value(j["input"]) * j["input"].get("count", 1) / j["output"].get("count", 1)
    if t in ("productivemetalworks:item_casting", "embers:stamping"):
        return ing_value(j["fluid"]) / (j.get("result", j.get("output", {})).get("count", 1))
    if t == "railcraft:rolling":
        n = sum(r.count("a") for r in j["pattern"])
        return n * ing_value(j["key"]["a"]) / j["result"]["count"]
    if t == "nuclearcraft:pressurizer":
        i = j["item_inputs"][0]; return ing_value(i) * i.get("count", 1) / j["item_outputs"][0].get("count", 1)
    if t == "modern_industrialization:compressor":
        i = j["item_inputs"][0]; return ing_value(i) * i["amount"] / j["item_outputs"][0]["amount"]
    if t == "modern_industrialization:forge_hammer":
        return ing_value(j["ingredient"]) * j.get("count", 1) / j["result"]["count"]
    if t == "minecraft:crafting_shaped":
        n = sum(1 for r in j["pattern"] for c in r if c != " " and ing_value(j["key"][c]))
        return n / j["result"]["count"]
    if t == "minecraft:crafting_shapeless":
        n = sum(ing_value(i) or 0 for i in j["ingredients"]); return n / j["result"]["count"]
    return None


def main():
    f = []
    for z, h in ZIPS.items():
        p = PKG / f"ATM10-Expanded-{z}.zip"
        if sha(p.read_bytes()) != h: f.append(f"215 {z} zip hash")
    jars = find_jars()
    for n in JARS:
        if n not in jars: f.append("jar not found " + n)
    srv = zipfile.ZipFile(PKG / "ATM10-Expanded-Server.zip")
    ato = jars["alltheores-3.2.0_neoforge_1.21.1.jar"]
    report = {}
    for m in UPSTREAM:
        up = ato.read(f"data/alltheores/recipe/arcfurnace/{m}/from_plate.json")
        if sha(up) != UPSTREAM[m]: f.append(m + " upstream pin")
        ours = (HERE / REL.format(m)).read_bytes()
        if sha(ours) != NEW[m]: f.append(m + " new hash")
        a, b = json.loads(up), json.loads(ours)
        if a["additives"] != [[]] or b["additives"] != []: f.append(m + " additives")
        a2 = dict(a); a2["additives"] = []
        if a2 != b: f.append(m + " differs beyond additives")
        if b["energy"] != 51200 or b["time"] != 100 or b["results"] != [{"item": f"alltheores:{m}_ingot"}] or b["input"] != {"tag": f"c:plates/{m}"}:
            f.append(m + " yield fields")
        if b["results"][0].get("count", 1) != 1: f.append(m + " count")
        if any(n.endswith(f"arcfurnace/{m}/from_plate.json") for n in srv.namelist()): f.append(m + " already overlaid in 215")
        # producers
        prods = []
        for name, z in jars.items():
            for n in z.namelist():
                if not n.endswith(".json") or not re.search(r"(^|/)recipes?/", n) or "advancement" in n: continue
                raw = z.read(n).decode("utf-8-sig", "ignore")
                if not re.search(r'(%s_plate"|plate_%s"|%s_sheet"|c:plates/%s")' % (m, m, m, m), raw): continue
                j = json.loads(raw)
                outs = json.dumps({k: j[k] for k in j if k in ("result", "results", "output", "item_outputs")})
                if not re.search(r'(%s_plate|plate_%s|%s_sheet|c:plates/%s)"' % (m, m, m, m), outs): continue
                c = cost(j, None)
                prods.append((name[:12], n.split("recipe/")[-1], c))
                if c is None: f.append(f"{m}: unrecognized producer {n}")
                elif c < 1: f.append(f"{m}: positive loop producer {n} cost {c}")
        report[m] = {"producers": len(prods), "min_ingots_per_plate": min(p[2] for p in prods if p[2] is not None)}
        # no second positive consumer: plate->ingot recipes must yield <=1 ingot
    for n in srv.namelist():
        if n.endswith(".js") and "server_scripts" in n:
            if re.search(rb"alltheores:arcfurnace/(tin|zinc|platinum|osmium|uranium)/from_plate", srv.read(n)): f.append("script names id " + n)
    for p in (ROOT / "development/packaging/candidates").glob("*.json"):
        if re.search(r"arcfurnace/(tin|zinc|platinum|osmium|uranium)/from_plate", p.read_text(encoding="utf-8")): f.append("plan collision " + p.name)
    plan = json.loads((HERE / "proposed-plan.json").read_text())
    c = plan["components"][KEY]
    if c["requires"] != {"alltheores": "3.2.0", "immersiveengineering": "12.4.2-194"}: f.append("requires")
    if sorted(o["destination"] for o in c["overlays"]) != sorted(REL.format(m) for m in UPSTREAM): f.append("overlay set")
    for o in c["overlays"]:
        m = o["destination"].split("/")[-2]
        if o["sha256"] != NEW[m] or "side" in o or "upstream_sha256" in o: f.append("overlay fields " + m)
    print(json.dumps({"producers": report, "failures": f}, indent=1))
    return 1 if f else 0


sys.exit(main())
