"""Find exact Minecraft and loader chunk-ticket API references in the locked ATM10 mod set."""
import io
import json
import struct
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
MODS = ROOT / "testing/baseline-8.6/mods"
OUTPUT = ROOT / "reference/audits/chunk-ticket-references-baseline-8.6.json"

METHODS = {
    "addRegionTicket", "removeRegionTicket", "setChunkForced", "updateChunkForced", "forceChunk",
    "addTicket", "removeTicket", "addTicketWithRadius", "removeTicketWithRadius",
}
NEEDLES = tuple(method.encode("ascii") for method in METHODS)
OWNERS = (
    "net/minecraft/server/level/",
    "net/neoforged/neoforge/common/world/chunk/",
    "net/minecraftforge/common/world/",
    "net/minecraftforge/common/ForgeChunkManager",
)


def method_references(data):
    if not any(token in data for token in NEEDLES):
        return []
    if data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("Invalid Java classfile header")
    count, = struct.unpack_from(">H", data, 8)
    constants = {}
    refs = []
    offset = 10
    index = 1
    while index < count:
        kind = data[offset]
        offset += 1
        if kind == 1:
            length, = struct.unpack_from(">H", data, offset)
            offset += 2
            constants[index] = data[offset:offset + length].decode("utf-8", errors="replace")
            offset += length
        elif kind in (7, 8, 16, 19, 20):
            constants[index], = struct.unpack_from(">H", data, offset)
            offset += 2
        elif kind in (10, 11, 12):
            pair = struct.unpack_from(">HH", data, offset)
            if kind == 12:
                constants[index] = pair
            else:
                refs.append(pair)
            offset += 4
        elif kind in (3, 4, 9, 17, 18):
            offset += 4
        elif kind in (5, 6):
            offset += 8
            index += 1
        elif kind == 15:
            offset += 3
        else:
            raise ValueError(f"Unknown Java constant: {kind}")
        index += 1
    matches = set()
    for owner_index, signature in refs:
        owner = constants[constants[owner_index]]
        method_index, descriptor_index = constants[signature]
        method = constants[method_index]
        if method in METHODS and owner.startswith(OWNERS):
            matches.add((owner, method, constants[descriptor_index]))
    return sorted(matches)


def scan_archive(archive, artifact, output, totals):
    for member in archive.infolist():
        if member.filename.endswith(".class"):
            totals["classes_scanned"] += 1
            for owner, method, descriptor in method_references(archive.read(member)):
                output.append({
                    "artifact": artifact, "class": member.filename.removesuffix(".class"),
                    "owner": owner, "method": method, "descriptor": descriptor,
                })
        elif member.filename.startswith("META-INF/jarjar/") and member.filename.endswith(".jar"):
            totals["nested_jars_scanned"] += 1
            with ZipFile(io.BytesIO(archive.read(member))) as nested:
                scan_archive(nested, f"{artifact}!/{member.filename}", output, totals)


def main():
    candidates = []
    totals = Counter()
    for origin in sorted(MODS.glob("*.jar")):
        totals["root_jars_scanned"] += 1
        with ZipFile(origin) as archive:
            scan_archive(archive, origin.name, candidates, totals)
    if totals["root_jars_scanned"] != 468:
        raise ValueError("Expected the locked unmodified ATM10 8.6 mod directory")
    roots = Counter(item["artifact"].split("!/", 1)[0] for item in candidates)
    document = {
        "status": "STATIC BASELINE INVENTORY",
        "scope": "Constant-pool references to named native and loader ticket APIs. References identify candidates for runtime tracing.",
        "open_scope": "Native vanilla claims, callbacks, indirect calls, reflection, scripts, externally configured tickets and actual effective footprint require separate verification.",
        "counts": dict(totals),
        "artifacts_with_references": dict(sorted(roots.items())),
        "references": sorted(candidates, key=lambda row: (row["artifact"], row["class"], row["owner"], row["method"], row["descriptor"])),
    }
    with OUTPUT.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(document, stream, indent=2)
        stream.write("\n")
    print(f"Scanned {totals['root_jars_scanned']} top-level and {totals['nested_jars_scanned']} nested JARs.")
    print(f"Identified {len(candidates)} ticket references across {len(roots)} top-level artifacts.")


if __name__ == "__main__":
    main()