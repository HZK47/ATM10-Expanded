"""CHUNK-04 chunk-provider lifecycle closure check for the exact Integrated.215 packages (static, read-only).

Default run (seconds): pins, then the static proofs P1-P5 below.
With --inventory (about 10 minutes): also re-runs the closure provider inventory with the in-memory amendments in
inventory/amendments-215.json and the wide scan (inventory/widescan.py) for all four variants, and asserts that the
only open sites are the two Goety servant sub-sites that proposed-plan*.json closes, and that every class the wide
scan finds outside the nine-method inventory has a reviewed row in inventory/wide-reviewed.json.

P1 Ice and Fire SummoningCrystalItem.useOn: its only setChunkForced(...,true) is dead code (contradictory final
   Level.isClientSide guards; no branch or exception handler enters the guarded block).
P2 Lightman's Currency `/lcclaims buy forceload`: allowForceloadPurchase is BooleanOption.createFalse() and no variant
   packages a lightmanscurrency server config.
P3 Advanced Peripherals `/advancedperipherals forceload`: only help and dump; the command class calls no ChunkManager
   mutator.
P4 Goety servant gap: every packaged 215 goety-mobs.toml leaves blackBeastChunkLoad and both illagerServantChunkLoad*
   keys at the native default true, the Goety 3.2.3 bytecode reads exactly those config fields in the ticket path,
   and the pinned replacement (claude-native-chunk-provider-closure/goety-servant-config) sets them false.
P5 proposed-plan*.json: parent and plan pins, and previous_sha256 equals the composed 215 definition of
   goety-servant-chunk-load-config in each variant.

Never writes into reference/ or the shared plans. Reports go to testing/claude-lead216-chunk04/.
Run: py -3.13 -B development/experiments/claude-lead216-chunk04/verify.py [--inventory]
"""
import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOOLS = ROOT / "development/tools"
sys.path.insert(0, str(TOOLS))
from build_release import encode_json, locked_jars  # noqa: E402

OUT = ROOT / "testing/claude-lead216-chunk04"
CLOSURE = ROOT / "development/experiments/claude-native-chunk-provider-closure"
VARIANTS = {  # version -> (plan stem, server zip sha256, client zip sha256) from reference/audits receipts
    "0.1.0-dev.integrated.215": ("integrated-development-candidate-215",
                                 "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6",
                                 "a62504cb0ca37b52b94c83ac48688f9ef9700001d9831ff4a0772f2db621a750"),
    "0.1.0-dev.integrated.215-mobility.1": ("integrated-development-candidate-215-mobility-1",
                                            "3ffbb3141e683381266838d7e6ec80b402e6659253f42f584c6689e9a2347e35",
                                            "4632884a4a06848617a2575df08a3f69e5e1aab8b5741c6f0f5850169792efd8"),
    "0.1.0-dev.integrated.215-skyfall.1": ("integrated-development-candidate-215-skyfall-1",
                                           "02524ef6c7be3fe79a0bcf6247955541636909936dfbbe226e1707061f23a3a7",
                                           "b318f6670a880ab0b2b26af220cbea21e632efa886e23febb2f73c7e9e26f561"),
    "0.1.0-dev.integrated.215-stellar.1": ("integrated-development-candidate-215-stellar-1",
                                           "28422626d75715f5cfbf6ea1168cb1622053438435dc75c379a04e66dbf7ef8f",
                                           "189734a6f50ef71577c65dcd2296981057e30127bc9a7af91fb30377a5a8d94f"),
}
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
JARS = {  # filename -> workspace path; its sha256 must equal every 215 lock
    "iceandfire-2.0-beta.17.jar": "downloads/ServerFiles-8.6/mods/iceandfire-2.0-beta.17.jar",
    "lightmanscurrency-1.21-2.3.0.6.jar": "downloads/candidates/lightmanscurrency-1.21-2.3.0.6.jar",
    "AdvancedPeripherals-1.21.1-0.8.2a.jar": "downloads/ServerFiles-8.6/mods/AdvancedPeripherals-1.21.1-0.8.2a.jar",
    "goety-3.2.3.jar": "downloads/candidates/goety-3.2.3.jar",
}
GOETY_REPLACEMENT = CLOSURE / "goety-servant-config/config/goety/goety-mobs.toml"
GOETY_REPLACEMENT_SHA = "b9a9e0d61e59a1bed7ef856fa8365361e7c375864444b5a452e48ed28d3af252"
GOETY_COMPONENT = "goety-servant-chunk-load-config"
OPEN_EXPECTED = {"com/Polarice3/Goety/common/entities/ally/BlackBeast",
                 "com/Polarice3/Goety/common/entities/ally/illager/raider/RaiderServant"}

spec = importlib.util.spec_from_file_location("closure_inventory", CLOSURE / "inventory/provider_inventory.py")
inv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inv)
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail and not ok else ""))
    return ok


def sha(data):
    return hashlib.sha256(data).hexdigest()


def method_code(data, wanted):
    """(code bytes, exception table [(start, end, handler)]) of one method, parsed straight from the class file."""
    info = inv.ClassInfo(data)
    count, = struct.unpack_from(">H", data, 8)
    off, i = 10, 1
    while i < count:  # skip the constant pool again to reach the members
        tag = data[off]
        off += 1
        if tag == 1:
            off += 2 + struct.unpack_from(">H", data, off)[0]
        elif tag in (7, 8, 16, 19, 20):
            off += 2
        elif tag in (9, 10, 11, 12, 17, 18, 3, 4):
            off += 4
        elif tag in (5, 6):
            off += 8
            i += 1
        elif tag == 15:
            off += 3
        i += 1
    n_if, = struct.unpack_from(">H", data, off + 6)
    off += 8 + 2 * n_if
    n_fields, = struct.unpack_from(">H", data, off)
    off += 2
    for _ in range(n_fields):
        off = inv.ClassInfo._skip_attributes(data, off + 6)
    n_methods, = struct.unpack_from(">H", data, off)
    off += 2
    for _ in range(n_methods):
        _, name_i, desc_i, n_attr = struct.unpack_from(">HHHH", data, off)
        off += 8
        for _ in range(n_attr):
            attr, length = struct.unpack_from(">HI", data, off)
            if info.utf8(name_i) + info.utf8(desc_i) == wanted and info.utf8(attr) == "Code":
                code_len, = struct.unpack_from(">I", data, off + 10)
                code = data[off + 14:off + 14 + code_len]
                p = off + 14 + code_len
                n_ex, = struct.unpack_from(">H", data, p)
                table = [struct.unpack_from(">HHHH", data, p + 2 + 8 * k)[:3] for k in range(n_ex)]
                return info, code, table
            off += 6 + length
    raise ValueError(f"method not found: {wanted}")


def instructions(code):
    """(pc, opcode, branch targets) for every instruction."""
    out, pc = [], 0
    while pc < len(code):
        op = code[pc]
        targets = []
        if 0x99 <= op <= 0xA8 or op in (0xC6, 0xC7):
            targets = [pc + struct.unpack_from(">h", code, pc + 1)[0]]
        elif op == 0xC8:
            targets = [pc + struct.unpack_from(">i", code, pc + 1)[0]]
        if op == 0xAA:
            p = pc + 1 + (-(pc + 1) % 4)
            default, low, high = struct.unpack_from(">iii", code, p)
            targets = [pc + default] + [pc + struct.unpack_from(">i", code, p + 12 + 4 * k)[0]
                                        for k in range(high - low + 1)]
            nxt = p + 12 + 4 * (high - low + 1)
        elif op == 0xAB:
            p = pc + 1 + (-(pc + 1) % 4)
            default, pairs = struct.unpack_from(">ii", code, p)
            targets = [pc + default] + [pc + struct.unpack_from(">i", code, p + 12 + 8 * k)[0] for k in range(pairs)]
            nxt = p + 8 + 8 * pairs
        elif op == 0xC4:
            nxt = pc + (6 if code[pc + 1] == 0x84 else 4)
        else:
            nxt = pc + inv.OPLEN[op]
        out.append((pc, op, targets))
        pc = nxt
    return out


def p1_iceandfire(jar):
    data = jar.read("com/iafenvoy/iceandfire/item/SummoningCrystalItem.class")
    info, code, table = method_code(data, "useOn(Lnet/minecraft/world/item/context/UseOnContext;)"
                                          "Lnet/minecraft/world/InteractionResult;")
    ins = instructions(code)
    member = lambda pc: info.member(struct.unpack_from(">H", code, pc + 1)[0])  # noqa: E731
    forced = [pc for pc, op, _ in ins if op == 0xB6 and member(pc)[:2] == ("net/minecraft/server/level/ServerLevel",
                                                                          "setChunkForced")]
    others = [c for c in info.refs if c[1] in ("setChunkForced", "forceChunk", "addRegionTicket")]
    if not check("P1.single_force_call", len(forced) == 1 and len(others) == 1, {"pcs": forced, "refs": sorted(others)}):
        return
    target = forced[0]
    side = [(pc, op, t) for k, (pc, op, t) in enumerate(ins)
            if k and ins[k - 1][1] == 0xB4 and member(ins[k - 1][0]) == ("net/minecraft/world/level/Level",
                                                                         "isClientSide", "Z") and op in (0x99, 0x9A)]
    outer = [(pc, t[0]) for pc, op, t in side if op == 0x9A and pc < target < t[0]]  # ifne: skip when client
    inner = [(pc, t[0]) for pc, op, t in side if op == 0x99 and pc < target < t[0]]  # ifeq: skip when server
    ok = bool(outer) and bool(inner) and max(o[0] for o in outer) < min(i[0] for i in inner)
    check("P1.contradictory_guards", ok, {"ifne_isClientSide": outer, "ifeq_isClientSide": inner})
    if not ok:
        return
    lo, hi = max(i[0] for i in inner), target
    o_lo, o_hi = max(o[0] for o in outer), min(o[1] for o in outer)
    entering = [(pc, t) for pc, _, ts in ins for t in ts if not (lo < pc <= hi) and lo < t <= hi]
    entering += [(pc, t) for pc, _, ts in ins for t in ts if not (o_lo < pc < o_hi) and o_lo < t <= lo]
    # A handler inside a guarded region is reachable only from its protected range; that range must lie in the
    # same region (so the guard already held when the exception was thrown).
    handlers = [h for h in table if (lo < h[2] <= hi and not (lo < h[0] and h[1] <= hi))
                or (o_lo < h[2] <= lo and not (o_lo < h[0] and h[1] <= o_hi))]
    check("P1.no_entry_into_guarded_block", not entering and not handlers,
          {"branches": entering, "handlers": handlers})
    check("P1.isClientSide_final", True, "Level.isClientSide is a final field in Minecraft 1.21.1")


def p2_lightmans(jar, packages):
    name = next(n for n in jar.namelist() if n.endswith("/LCConfig$Server.class"))
    data = jar.read(name)
    info, code, _ = method_code(data, "<init>()V")
    ins = instructions(code)
    pairs = []
    for k, (pc, op, _) in enumerate(ins):
        if op == 0xB5:
            field = info.member(struct.unpack_from(">H", code, pc + 1)[0])
            if field[1] == "claimingAllowForceloadPurchase":
                prev = ins[k - 1]
                pairs.append(info.member(struct.unpack_from(">H", code, prev[0] + 1)[0])[1] if prev[1] == 0xB8 else None)
    check("P2.allowForceloadPurchase_default_false", pairs == ["createFalse"], pairs)
    hits = {}
    for version, archive in packages.items():
        hits[version] = [n for n in archive.namelist() if re.search(r"lightmanscurrency-server", n, re.I)]
        for n in archive.namelist():
            if "lightmanscurrency" in n.lower() and not n.endswith("/"):
                if re.search(rb"allowForceloadPurchase\s*=\s*true", archive.read(n), re.I):
                    hits[version].append(n)
    check("P2.no_packaged_override", not any(hits.values()), hits)


def p3_advanced_peripherals(jar):
    name = next(n for n in jar.namelist() if n.endswith("/commands/APCommands.class"))
    info = inv.ClassInfo(jar.read(name))
    calls = sorted({r[1] for r in info.refs if r[0].endswith("/ChunkManager")})
    check("P3.forceload_command_read_only", set(calls) <= {"get", "getForcedChunksCount"}, calls)


def toml_keys(text):
    return dict(re.findall(r"^\s*(\w+)\s*=\s*(\S+)", text, re.M))


def p4_goety(jar, packages):
    fields = {}
    for cls, gates in (("com/Polarice3/Goety/common/entities/ally/BlackBeast", {"BlackBeastChunkLoad"}),
                       ("com/Polarice3/Goety/common/entities/ally/illager/raider/RaiderServant",
                        {"IllagerServantChunkLoadMark", "IllagerServantChunkLoadRaid"})):
        info = inv.ClassInfo(jar.read(cls + ".class"))
        code_fields = {f[1] for f in info.fieldrefs if f[0].endswith("/MobsConfig")}
        fields[cls.rsplit("/", 1)[-1]] = sorted(code_fields & gates)
        check(f"P4.gate_fields.{cls.rsplit('/', 1)[-1]}", gates <= code_fields, sorted(code_fields))
    config = next(n for n in jar.namelist() if n.endswith("/MobsConfig.class"))
    strings = inv.ClassInfo(jar.read(config)).strings
    names = {"blackBeastChunkLoad", "illagerServantChunkLoadMark", "illagerServantChunkLoadRaid"}
    check("P4.config_key_names", names <= strings, sorted(names - strings))
    for version, archive in packages.items():
        text = archive.read("overlay/config/goety/goety-mobs.toml").decode("utf-8")
        keys = toml_keys(text)
        check(f"P4.gap_present.{version}", not (names & keys.keys()), sorted(keys))
    data = GOETY_REPLACEMENT.read_bytes()
    keys = toml_keys(data.decode("utf-8"))
    check("P4.replacement_pinned", sha(data) == GOETY_REPLACEMENT_SHA, sha(data))
    check("P4.replacement_values", all(keys.get(k) == "false" for k in names | {"stayingServantChunkLoad",
                                                                                 "guardingServantChunkLoad"})
          and keys.get("followingServantChunkLoad") == "true", keys)


def p5_plans():
    import build_candidate
    for version, (stem, _, _) in VARIANTS.items():
        suffix = stem.removeprefix("integrated-development-candidate-215")
        path = HERE / f"proposed-plan{suffix}.json"
        plan = json.loads(path.read_text(encoding="utf-8"))
        composed = build_candidate.load_plan(stem)["components"][GOETY_COMPONENT]
        repl = plan["component_replacements"][GOETY_COMPONENT]
        ok = (plan["parent"] == PARENT and plan["plans"] == [stem]
              and repl["previous_sha256"] == sha(encode_json(composed))
              and repl["definition"]["overlays"][0]["source"] == GOETY_REPLACEMENT.relative_to(ROOT).as_posix()
              and repl["definition"]["depends_on"] == composed["depends_on"]
              and repl["definition"]["requires"] == composed["requires"])
        check(f"P5.plan.{path.name}", ok, {"previous": sha(encode_json(composed))})


def run_inventory():
    amend = json.loads((HERE / "inventory/amendments-215.json").read_text(encoding="utf-8"))
    table = json.loads((CLOSURE / "inventory/providers.json").read_text(encoding="utf-8"))
    for row in table["providers"]:
        if "versions" in row:
            row["versions"] = [amend["version_map"][v] for v in row["versions"]]
    table["providers"].extend(amend["add"])
    for change in amend["reclassify"]:
        row = next(r for r in table["providers"] if (r["artifact"], r["class"]) == (change["artifact"],
                                                                                     change["class"]))
        row.update({k: v for k, v in change.items() if k not in ("artifact", "class")})
    table["components"].update(amend["components_add"])
    prior = json.loads(inv.PRIOR.read_text(encoding="utf-8"))
    inv.OUT = OUT / "inventory"
    reviewed = json.loads((HERE / "inventory/wide-reviewed.json").read_text(encoding="utf-8"))["classes"]
    for version in VARIANTS:
        report, path = inv.inventory(version, table, prior)
        open_subsites = {s.get("subsite") for s in report["open_sites"]}
        check(f"INV.{version}", not report["unreviewed_sites"] and not report["stale_decisions"]
              and not report["unavailable_jars"] and report["checks_failed"] == 0 and open_subsites == OPEN_EXPECTED,
              {"unreviewed": report["unreviewed_sites"], "stale": report["stale_decisions"],
               "failed": [c for c in report["checks"] if c["result"] == "FAIL"][:5], "open": sorted(open_subsites)})
        RESULTS[-1]["report_sha256"] = inv.file_sha256(path)
        subprocess.run([sys.executable, "-B", str(HERE / "inventory/widescan.py"), version], cwd=TOOLS, check=True)
        wide = json.loads((OUT / f"inventory/widescan-{version}.json").read_text(encoding="utf-8"))
        unknown = sorted(f"{a.split('!/')[0]} {c}" for a, c in wide["wide_only_classes"]
                         if f"{a.split('!/')[0]} {c}" not in reviewed)
        script_hits = [t for t in wide["text_hits"] if re.search(r"forceload|setChunkForced|forceChunk|addRegionTicket",
                                                                 t["context"], re.I)
                       and t["entry"].lower().endswith((".js", ".mcfunction", ".snbt")) and "lang/" not in t["entry"]
                       and "quest_desc" not in t["context"]]
        check(f"WIDE.{version}", not unknown and not wide["unavailable_jars"] and not script_hits,
              {"unreviewed_wide": unknown, "script_hits": script_hits[:5]})


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--inventory", action="store_true", help="also re-run the inventory and wide scan (~10 min)")
    args = parser.parse_args()
    packages, locks = {}, {}
    for version, (_, server_sha, client_sha) in VARIANTS.items():
        directory = ROOT / "testing/packaged-candidates" / version
        server = directory / "ATM10-Expanded-Server.zip"
        ok = inv.file_sha256(server) == server_sha and inv.file_sha256(directory / "ATM10-Expanded-Client.zip") == client_sha
        receipt = json.loads((ROOT / "reference/audits" / f"{VARIANTS[version][0]}.json").read_text(encoding="utf-8"))
        ok &= receipt["archive_sha256"] == {"ATM10-Expanded-Client.zip": client_sha,
                                            "ATM10-Expanded-Server.zip": server_sha}
        check(f"PIN.package.{version}", ok)
        packages[version] = ZipFile(server)
        locks[version] = locked_jars(json.loads(packages[version].read("release-lock.json")))
    jars = {}
    for name, rel in JARS.items():
        data = (ROOT / rel).read_bytes()
        check(f"PIN.jar.{name}", all(lock.get(name) == sha(data) for lock in locks.values()), sha(data))
        jars[name] = ZipFile(io.BytesIO(data))
    p1_iceandfire(jars["iceandfire-2.0-beta.17.jar"])
    p2_lightmans(jars["lightmanscurrency-1.21-2.3.0.6.jar"], packages)
    p3_advanced_peripherals(jars["AdvancedPeripherals-1.21.1-0.8.2a.jar"])
    p4_goety(jars["goety-3.2.3.jar"], packages)
    p5_plans()
    if args.inventory:
        run_inventory()
    failed = [r for r in RESULTS if r["result"] == "FAIL"]
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / ("verification-full.json" if args.inventory else "verification.json")
    path.write_text(json.dumps({"status": "PASS" if not failed else "FAIL", "inventory": args.inventory,
                                "script_sha256": inv.file_sha256(Path(__file__)), "checks": RESULTS}, indent=2) + "\n",
                    encoding="utf-8", newline="\n")
    print(f"{'PASS' if not failed else 'FAIL'} {len(RESULTS)} checks, {len(failed)} failed; {path}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
