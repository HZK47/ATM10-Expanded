"""Wide static scan for chunk-loading paths the named-method inventory does not see (read-only).

The closure inventory (audit_candidate_chunk_tickets + provider_inventory) lists only calls of nine method names on
vanilla/NeoForge owners. This scan, over the same hash-locked server JARs (and nested jar-in-jar) of one exact
candidate, also records:
  W1 any member reference into ForcedChunksSavedData, ForcedChunkManager, TicketController, TicketHelper,
     RegisterTicketControllersEvent, DistanceManager, TicketType.create, ServerLevel.getForcedChunks,
     ChunkMap.updatePlayerStatus / ServerLevel.addNewPlayer|addDuringTeleport style player insertion;
  W2 string literals naming forceload / setChunkForced / forceChunk / addRegionTicket / ForcedChunks (reflection or
     command dispatch);
  W3 subclasses of DistanceManager, ServerChunkCache, TicketController;
and scans packaged and upstream server text (KubeJS, datapacks, mcfunctions, FTB quest rewards, configs) for
`forceload` commands and script calls of the ticket API.
Output: testing/claude-lead216-chunk04/inventory/widescan-<version>.json
Run from development/tools:  py -3.13 -B ../experiments/claude-lead216-chunk04/inventory/widescan.py <version>
"""
import argparse, hashlib, importlib.util, io, json, re, sys
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "development/tools"))
import audit_candidate_chunk_tickets as shared  # noqa: E402
from build_release import SERVER as UPSTREAM_SERVER  # noqa: E402
BASE = ROOT / "development/experiments/claude-native-chunk-provider-closure/inventory/provider_inventory.py"
spec = importlib.util.spec_from_file_location("closure_inventory", BASE)
inv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inv)

OWNERS = {
    "net/minecraft/world/level/ForcedChunksSavedData": None,
    "net/neoforged/neoforge/common/world/chunk/ForcedChunkManager": None,
    "net/neoforged/neoforge/common/world/chunk/TicketController": None,
    "net/neoforged/neoforge/common/world/chunk/TicketHelper": None,
    "net/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent": None,
    "net/minecraft/server/level/DistanceManager": None,
    "net/minecraft/server/level/TicketType": {"create"},
    "net/minecraft/server/level/ServerLevel": {"getForcedChunks", "addNewPlayer", "addDuringTeleport",
                                               "addRespawnedPlayer", "addDuringCommandTeleport"},
    "net/minecraft/server/level/ChunkMap": {"updatePlayerStatus", "getDistanceManager"},
    "net/minecraft/server/level/ServerChunkCache": {"getDistanceManager"},
}
SUPERS = {"net/minecraft/server/level/DistanceManager", "net/minecraft/server/level/ServerChunkCache",
          "net/neoforged/neoforge/common/world/chunk/TicketController"}
NEEDLES = tuple({o.rsplit("/", 1)[1].encode() for o in OWNERS} | {b"forceload", b"setChunkForced", b"forceChunk",
                                                                  b"addRegionTicket", b"ForcedChunks"})
LITERAL = re.compile(r"forceload|setChunkForced|forceChunk|addRegionTicket|ForcedChunks", re.I)
TEXT = re.compile(rb"forceload|setChunkForced|forceChunk|addRegionTicket|ForcedChunk|TicketController|"
                  rb"addTicket|chunkload|chunk_load|chunkLoad|keepLoaded|keep_loaded", re.I)
TEXT_EXT = (".js", ".mcfunction", ".snbt", ".json", ".toml", ".cfg", ".txt", ".json5", ".zs", ".properties")


def walk(archive, artifact, out, counter):
    for member in archive.infolist():
        name = member.filename
        if name.endswith(".class"):
            data = archive.read(member)
            counter["classes"] += 1
            if not any(n in data for n in NEEDLES):
                continue
            info = inv.ClassInfo(data)
            hits = []
            for ref in sorted(info.refs | info.fieldrefs):
                wanted = OWNERS.get(ref[0], False)
                if wanted is None or (wanted and ref[1] in wanted):
                    hits.append("W1 " + ".".join(ref[:2]) + ref[2])
            lits = sorted({info.utf8(e[1]) for e in info.cp if e and e[0] == 8 and LITERAL.search(info.utf8(e[1]))})
            hits += ["W2 " + s[:160] for s in lits]
            if info.super in SUPERS:
                hits.append("W3 extends " + info.super)
            if hits:
                out.append({"artifact": artifact, "class": info.name, "hits": hits})
        elif name.startswith("META-INF/jarjar/") and name.endswith(".jar"):
            with ZipFile(io.BytesIO(archive.read(member))) as nested:
                walk(nested, f"{artifact}!/{name}", out, counter)


def text_scan(path, label, out):
    with ZipFile(path) as archive:
        for member in archive.infolist():
            name = member.filename
            if name.lower().endswith(".zip"):
                continue
            if not name.lower().endswith(TEXT_EXT) or not (name.startswith(("overlay/", "kubejs/", "config/",
                    "defaultconfigs/", "datapacks/", "global_packs/", "world/")) or "/kubejs/" in name
                    or "/config/" in name or "/defaultconfigs/" in name or "datapacks" in name):
                continue
            data = archive.read(member)
            for m in TEXT.finditer(data):
                start = max(0, m.start() - 60)
                out.append({"source": label, "entry": name,
                            "context": data[start:m.end() + 60].decode("utf-8", "replace").replace("\n", " ")})


def main():
    p = argparse.ArgumentParser()
    p.add_argument("version")
    a = p.parse_args()
    found, counter = [], Counter()
    original = shared.scan_archive

    def scan_archive(archive, artifact, output, totals):
        original(archive, artifact, output, totals)
        walk(archive, artifact, found, counter)
    shared.scan_archive = scan_archive
    try:
        audit = shared.audit_candidate(a.version)
    finally:
        shared.scan_archive = original
    narrow = sorted({(r["artifact"], r["class"]) for r in audit["references"]})
    directory = ROOT / "testing/packaged-candidates" / a.version
    texts = []
    text_scan(directory / "ATM10-Expanded-Server.zip", "candidate-server", texts)
    text_scan(UPSTREAM_SERVER, "upstream-server", texts)
    doc = {"version": a.version, "candidate_server_sha256": audit["candidate_sha256"],
           "locked_server_jars": audit["locked_server_jars"], "unavailable_jars": audit["unavailable_jars"],
           "counts": dict(counter), "narrow_sites": [list(k) for k in narrow],
           "wide_hits": found,
           "wide_only_classes": sorted({(h["artifact"], h["class"]) for h in found} - set(narrow)),
           "text_hits": texts}
    out = ROOT / "testing/claude-lead216-chunk04/inventory" / f"widescan-{a.version}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(out, hashlib.sha256(out.read_bytes()).hexdigest(), "wide", len(found), "wide-only",
          len(doc["wide_only_classes"]), "text", len(texts), "unavailable", len(audit["unavailable_jars"]))


if __name__ == "__main__":
    main()
