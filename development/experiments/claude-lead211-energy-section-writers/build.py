"""ENERGY-03: audit every server JAR of Integrated.211-stellar.1 for block-state writers that bypass the
Stellar sector mutation observer (owner console: LevelChunk.setBlockState plus PalettedContainer
getAndSet(I,Object)/set(I,Object)/read(FriendlyByteBuf)).

Offline and read-only. Inputs are pinned to the 211-stellar release lock; every JAR (including nested
Jar-in-Jar members) is hashed, its class files parsed for constant-pool references, and each candidate class
is confirmed with javap from the pinned Temurin JDK. Output: testing/claude-lead211-energy/section-writer-audit.json
(frozen: a rerun must reproduce the same bytes). Exit status 1 if an UNREVIEWED bypass remains.
"""
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_release import locked_jars, write_zip  # noqa: E402

VERSION = "0.1.0-dev.integrated.211-stellar.1"
PACKAGE = ROOT / "testing/packaged-candidates" / VERSION
SERVER_SHA = "c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43"
CLIENT_SHA = "d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab"
LOCK_SHA = "3dc382d8910c96741c3279bcc1f17a6726eceab34fab666a4f01705919ab997c"
OBSERVER_JAR = "atmx-stellar-owner-console-0.2.72.jar"
OBSERVER_SHA = "ff3a7dcf0ba69860df5adeb10a7b81b9379f396e3295aa8cf0c6c0793f018a03"
NEO = ROOT / "testing/release-server-0.1.0-dev.integrated.21/libraries/net/neoforged/neoforge/21.1.266/neoforge-21.1.266-server.jar"
NEO_SHA = "1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331"
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")
OUT = ROOT / "testing/claude-lead211-energy"
REVIEW = SOURCE / "reviewed.json"

CHUNK = "net/minecraft/world/level/chunk/"
SECTION, PALETTE, ACCESS, LEVEL_CHUNK = (CHUNK + n for n in ("LevelChunkSection", "PalettedContainer",
                                                             "ChunkAccess", "LevelChunk"))
# Fields whose replacement swaps tracked block-state storage without a bound setter.
STORAGE_FIELDS = {(SECTION, "states"), (PALETTE, "data"), (ACCESS, "sections"), (LEVEL_CHUNK, "sections")}
STORAGE_DESCRIPTORS = {("sections", f"[L{SECTION};"), ("states", f"L{PALETTE};"), ("data", f"L{PALETTE}$Data;")}
MIXIN_TARGETS = {SECTION, PALETTE, ACCESS, LEVEL_CHUNK, CHUNK + "PalettedContainer$Data"}
REFLECTION = ("getDeclaredField", "findSetter", "findVarHandle", "setPrivateValue", "putObject", "putReference")
REGION_WRITERS = {("net/minecraft/world/level/chunk/storage/RegionFile", "write"),
                  ("net/minecraft/world/level/chunk/storage/RegionFileStorage", "write"),
                  ("net/minecraft/world/level/chunk/storage/IOWorker", "store")}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def constant_pool(data):
    """Return (class refs, member refs [(kind, owner, name, desc)], utf8 strings) from one class file."""
    require(data[:4] == b"\xca\xfe\xba\xbe", "not a class file")
    count = struct.unpack(">H", data[8:10])[0]
    pos, i, entries = 10, 1, {}
    while i < count:
        tag = data[pos]
        if tag == 1:
            length = struct.unpack(">H", data[pos + 1:pos + 3])[0]
            entries[i] = ("utf8", data[pos + 3:pos + 3 + length].decode("utf-8", "replace"))
            pos += 3 + length
        elif tag in (7, 8, 16, 19, 20):
            entries[i] = (tag, struct.unpack(">H", data[pos + 1:pos + 3])[0])
            pos += 3
        elif tag in (9, 10, 11, 12, 17, 18):
            entries[i] = (tag, *struct.unpack(">HH", data[pos + 1:pos + 5]))
            pos += 5
        elif tag == 15:
            pos += 4
        elif tag in (3, 4):
            pos += 5
        elif tag in (5, 6):
            pos += 9
            i += 1
        else:
            raise ValueError(f"unknown constant tag {tag}")
        i += 1
    utf = {k: v[1] for k, v in entries.items() if v[0] == "utf8"}
    classes = {utf[v[1]] for v in entries.values() if v[0] == 7}
    members = []
    for v in entries.values():
        if v[0] in (9, 10, 11):
            owner = utf[entries[v[1]][1]]
            name, desc = utf[entries[v[2]][1]], utf[entries[v[2]][2]]
            members.append(({9: "field", 10: "method", 11: "imethod"}[v[0]], owner, name, desc))
    return classes, members, set(utf.values())


def scan_class(data):
    classes, members, strings = constant_pool(data)
    reasons = []
    for kind, owner, name, desc in members:
        if kind == "field" and (owner, name) in STORAGE_FIELDS:
            reasons.append(f"storage-field:{owner.rsplit('/', 1)[1]}.{name}")
        if kind == "field" and (name, desc) in STORAGE_DESCRIPTORS and (owner, name) not in STORAGE_FIELDS:
            # Mixin @Shadow writes reference the mixin class as owner; match storage fields by name and type too.
            reasons.append(f"storage-descriptor:{owner.rsplit('/', 1)[1]}.{name}")
        if kind == "method" and name == "<init>" and owner in (SECTION, LEVEL_CHUNK):
            reasons.append(f"constructs:{owner.rsplit('/', 1)[1]}")
        if (owner, name) in REGION_WRITERS:
            reasons.append(f"region-write:{owner.rsplit('/', 1)[1]}.{name}")
    if "Lorg/spongepowered/asm/mixin/Mixin;" in strings:
        targets = {t for t in MIXIN_TARGETS if t in classes or f"L{t};" in strings or t.replace("/", ".") in strings}
        reasons += [f"mixin-target:{t.rsplit('/', 1)[1]}" for t in sorted(targets)]
    chunk_storage_named = any(t in classes or t.replace("/", ".") in strings for t in (SECTION, PALETTE))
    if chunk_storage_named and any(r in strings for r in REFLECTION):
        reasons.append("reflection-near-chunk-storage")
    return sorted(set(reasons))


def iter_jar(name, data, depth=0):
    with ZipFile(io.BytesIO(data)) as archive:
        for entry in sorted(archive.namelist()):
            if entry.endswith(".class") and not entry.startswith("META-INF/versions/"):
                yield name, entry[:-6], archive.read(entry)
            elif entry.endswith(".jar") and depth < 3:
                inner = archive.read(entry)
                yield from iter_jar(f"{name}!{entry}", inner, depth + 1)


def resolve_jars(server_zip, lock):
    jars = locked_jars(lock) | {r["filename"]: r["sha256"] for r in lock["additions"] if r.get("server")}
    overlay = {n.rsplit("/", 1)[1]: n for n in server_zip.namelist() if n.startswith("overlay/mods/") and n.endswith(".jar")}
    cache = {r["filename"]: r.get("cache_filename") or r["filename"] for r in (*lock["additions"], *lock.get("replacements", ()))}
    resolved = {}
    for name, expected in sorted(jars.items()):
        if name in overlay:
            data = server_zip.read(overlay[name])
        else:
            # The last folder holds the two Modrinth supplements absent from downloads/ (hash-checked like the rest).
            for folder in ("downloads/candidates", "downloads/ServerFiles-8.6/mods",
                           "development/experiments/assembly-control/artifacts"):
                path = ROOT / folder / cache.get(name, name)
                if path.is_file() and sha256(path.read_bytes()).hexdigest() == expected:
                    data = path.read_bytes()
                    break
            else:
                raise ValueError(f"Locked server JAR unavailable at its pin: {name}")
        require(sha256(data).hexdigest() == expected, f"Locked JAR bytes differ: {name}")
        resolved[name] = data
    return resolved


def javap_confirm(jar_bytes, class_name, reasons, scratch):
    """Turn constant-pool hits into exact bytecode evidence (putfield / aastore / annotations)."""
    path = scratch / (sha256(jar_bytes).hexdigest()[:16] + ".jar")
    if not path.exists():
        path.write_bytes(jar_bytes)
    text = subprocess.run([str(JDK / "javap.exe"), "-c", "-p", "-v", "-classpath", str(path), class_name.replace("/", ".")],
                          capture_output=True, encoding="utf-8", errors="replace", timeout=120).stdout
    evidence = {}
    for owner, field in STORAGE_FIELDS:
        ref = f"{owner}.{field}:"
        evidence[f"putfield {owner.rsplit('/', 1)[1]}.{field}"] = len(re.findall(r"putfield\s+#\d+\s+// Field " + re.escape(ref), text))
    evidence["aastore"] = len(re.findall(r"\baastore\b", text))
    for kind in ("Overwrite", "Redirect", "ModifyArg", "ModifyVariable", "WrapOperation", "Inject", "Accessor", "Mutable"):
        evidence[kind] = text.count(f"Lorg/spongepowered/asm/mixin/{kind};") + \
            text.count(f"Lorg/spongepowered/asm/mixin/injection/{kind};") + \
            text.count(f"Lorg/spongepowered/asm/mixin/gen/{kind};") + \
            text.count(f"Lcom/llamalad7/mixinextras/injector/wrapoperation/{kind};")
    targeted = sorted(set(re.findall(r'(?:method|value)=\["?([A-Za-z_$<>]+[^"\]]*)', text)))
    evidence["annotation_methods"] = [m for m in targeted if any(k in m for k in
                                      ("getAndSet", "set(", "setBlockState", "states", "sections", "data", "read",
                                       "<init>", "copy", "recreate", "swap", "acquire", "release"))][:20]
    mixin = re.search(r"org\.spongepowered\.asm\.mixin\.Mixin\(\s*(?:value|targets)=\[([^\]]*)\]", text)
    if mixin:
        evidence["mixin_targets"] = sorted(mixin_target(t) for t in mixin.group(1).split(",") if t.strip())
    return {k: v for k, v in evidence.items() if v}


def mixin_target(raw):
    """javap prints class targets as `class Lpkg/Name;` and string targets as quoted names."""
    name = raw.strip().removeprefix("class ").strip('"')
    if name.startswith("L") and name.endswith(";"):
        name = name[1:-1]
    return name.replace("/", ".")


STORAGE_DOTTED = {t.replace("/", ".") for t in MIXIN_TARGETS}
BYPASS_KINDS = ("Overwrite", "Redirect", "ModifyArg", "ModifyVariable", "WrapOperation", "Accessor", "Mutable")


def rule_classification(row):
    """Explicit, deterministic rules. Anything they cannot decide needs an entry in reviewed.json."""
    reasons, code = row["reasons"], row.get("bytecode", {})
    if all(r.startswith("mixin-target:") for r in reasons):
        targets = set(code.get("mixin_targets", ()))
        if not targets:
            return None
        hit = targets & STORAGE_DOTTED
        if not hit:
            return ("NOT_STORAGE_MIXIN", "Declared @Mixin targets " + ", ".join(sorted(targets)) +
                    "; chunk-storage types appear only in member signatures.")
        if not any(code.get(k) for k in BYPASS_KINDS) and not any(k.startswith("putfield") for k in code):
            return ("INJECT_ONLY_STORAGE_MIXIN", "Targets " + ", ".join(sorted(hit)) + " with @Inject only and no "
                    "storage-field write; an @Inject cannot remove the observer's HEAD injections.")
    return None


HOLD_DIR = SOURCE / "fission-void-observer"
HOLD_ARTIFACT = "atmx-nc-fission-void-observer-0.1.0.jar"
HOLD_MIXIN = "dev.atmx.ncvoidobserver.mixin.FissionVoidSectionObserverMixin"
NUCLEARCRAFT = ROOT / "downloads/candidates/NuclearCraft-1.21.1-1.3.14.jar"
NUCLEARCRAFT_SHA = "d8ba2eb634f87179341c7183f7dfac75d463d84d5ca7c0189e9d600cc72d1a2f"
PROFILE = ROOT / "testing/release-server-0.1.0-dev.integrated.21"
LIBRARIES = PROFILE / "libraries"
NEO_UNIVERSAL = LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar"
SRG = LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar"
EXTRA = SRG.with_name("server-1.21.1-20240808.144430-extra.jar")
SPONGE = LIBRARIES / "net/fabricmc/sponge-mixin/0.16.4+mixin.0.8.7/sponge-mixin-0.16.4+mixin.0.8.7.jar"
PLATFORM = {
    NEO_UNIVERSAL: "5bea2a49d1d661159ad966c983543c21531a94760dd3db13544752a25e54dd14",
    SRG: "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71",
    EXTRA: "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd",
    SPONGE: "921a2ca066d82d15d2939efd5eb22754e308db74b1e4277130a76625c3638dfd",
}


def javap_text(jar, class_name, *options):
    return subprocess.run([str(JDK / "javap.exe"), "-c", "-p", "-constants", *options, "-classpath", str(jar), class_name],
                          capture_output=True, encoding="utf-8", errors="replace", timeout=120, check=True).stdout


def member(text, prefix):
    parts = [m for m in re.split(r"(?=^  [^ \r\n])", text, flags=re.M) if m.startswith("  " + prefix)]
    require(len(parts) == 1, f"expected one member {prefix}")
    return parts[0]


def verify_native_paths():
    """Prove the observed path and the bypass from the pinned bytecode."""
    require(sha256(NUCLEARCRAFT.read_bytes()).hexdigest() == NUCLEARCRAFT_SHA, "NuclearCraft differs")
    for path, expected in PLATFORM.items():
        require(sha256(path.read_bytes()).hexdigest() == expected, f"platform differs: {path.name}")
    section = javap_text(NEO, "net.minecraft.world.level.chunk.LevelChunkSection")
    unlocked = member(section, "public net.minecraft.world.level.block.state.BlockState setBlockState(int, int, int, "
                      "net.minecraft.world.level.block.state.BlockState, boolean)")
    require("PalettedContainer.getAndSetUnchecked:(IIILjava/lang/Object;)Ljava/lang/Object;" in unlocked,
            "unlocked section setter no longer uses getAndSetUnchecked")
    palette = javap_text(NEO, "net.minecraft.world.level.chunk.PalettedContainer")
    require("Method getAndSet:(ILjava/lang/Object;)Ljava/lang/Object;" in member(palette, "public T getAndSetUnchecked("),
            "getAndSetUnchecked no longer delegates to the observed getAndSet(int, T)")
    bomb = javap_text(NUCLEARCRAFT, "igentuman.nc.entity.PrimedFissionBombEntity")
    void = member(bomb, "private void voidSection(net.minecraft.server.level.ServerLevel, int, int, int)")
    require(void.count("class net/minecraft/world/level/chunk/LevelChunkSection") == 1
            and re.search(r"LevelChunkSection.\"<init>\":\(Lnet/minecraft/core/Registry;\)V\s+\d+: aastore", void)
            and "LevelChunk.getSections:" in void and "getChunkNow:(II)" in void
            and "getSectionIndexFromSectionY:(I)I" in void
            and void.count("LevelChunkSection.setBlockState:(IIILnet/minecraft/world/level/block/state/BlockState;Z)") == 1,
            "voidSection no longer has exactly one wholesale replacement beside the observed per-cell branch")
    return {"observed_chain": "LevelChunkSection.setBlockState(x,y,z,state,false) -> PalettedContainer.getAndSetUnchecked"
                              " -> getAndSet(int,T) [observer HEAD]",
            "bypass": "PrimedFissionBombEntity.voidSection: new LevelChunkSection(Registry) aastore into getSections()"}


def build_hold():
    proofs = verify_native_paths()
    flag = "-DlegacyClassPath="
    lines = NEO.with_name("win_args.txt").read_text(encoding="utf-8").splitlines()
    libs = [(PROFILE / n).resolve(strict=True) for n in
            next(l.removeprefix(flag) for l in lines if l.startswith(flag)).split(";")]
    require(SPONGE in libs and all(l.is_relative_to(LIBRARIES) for l in libs), "unexpected library scope")
    cp = ";".join(p.as_posix() for p in dict.fromkeys((NEO, SRG, EXTRA, NEO_UNIVERSAL, NUCLEARCRAFT, *libs)))
    with TemporaryDirectory(dir=OUT) as folder:
        scratch = Path(folder)
        classes = scratch / "classes"
        classes.mkdir()
        (scratch / "compile.args").write_text("\n".join(("--release", "21", "-proc:none", "-encoding", "UTF-8",
            "-classpath", f'"{cp}"', "-d", f'"{classes.as_posix()}"',
            f'"{(HOLD_DIR / "FissionVoidSectionObserverMixin.java").as_posix()}"')) + "\n", encoding="utf-8")
        subprocess.run([str(JDK / "javac.exe"), "@" + str(scratch / "compile.args")], cwd=scratch, check=True,
                       capture_output=True, timeout=120)
        compiled = HOLD_MIXIN.replace(".", "/") + ".class"
        require([p.relative_to(classes).as_posix() for p in classes.rglob("*.class")] == [compiled], "extra classes")
        config = json.loads((HOLD_DIR / "atmxncvoidobserver.mixins.json").read_text(encoding="utf-8"))
        require(config["server"] == ["FissionVoidSectionObserverMixin"] and "mixins" not in config, "server-only")
        files = {"META-INF/neoforge.mods.toml": (HOLD_DIR / "neoforge.mods.toml").read_bytes(),
                 "atmxncvoidobserver.mixins.json": (HOLD_DIR / "atmxncvoidobserver.mixins.json").read_bytes(),
                 compiled: (classes / compiled).read_bytes()}
        artifact = scratch / HOLD_ARTIFACT
        write_zip(artifact, files)
        verbose = javap_text(artifact, HOLD_MIXIN, "-v")
        require('value="NEW"' in verbose and "net/minecraft/world/level/chunk/LevelChunkSection" in verbose
                and "voidSection(Lnet/minecraft/server/level/ServerLevel;III)V" in verbose and "allow=1" in verbose
                and "require=1" in verbose and "LevelChunkSection.setBlockState:(IIILnet/minecraft/world/level/block/"
                "state/BlockState;Z)" in verbose and "hasOnlyAir" in verbose, "compiled hold changed")
        payload = artifact.read_bytes()
    target = OUT / HOLD_ARTIFACT
    if target.exists():
        require(target.read_bytes() == payload, "Frozen hold JAR differs")
    else:
        target.write_bytes(payload)
    return {**proofs, "artifact": HOLD_ARTIFACT, "artifact_sha256": sha256(payload).hexdigest(),
            "mod_id": "atmxncvoidobserver", "dedicated_server_only": True,
            "source_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(HOLD_DIR.iterdir())
                              if p.is_file() and p.name != "README.md"}}


def main():
    require(sha256((PACKAGE / "ATM10-Expanded-Server.zip").read_bytes()).hexdigest() == SERVER_SHA, "server package differs")
    require(sha256((PACKAGE / "ATM10-Expanded-Client.zip").read_bytes()).hexdigest() == CLIENT_SHA, "client package differs")
    require(sha256(NEO.read_bytes()).hexdigest() == NEO_SHA, "NeoForge server JAR differs")
    reviewed = json.loads(REVIEW.read_text(encoding="utf-8"))
    with ZipFile(PACKAGE / "ATM10-Expanded-Server.zip") as server_zip:
        raw_lock = server_zip.read("release-lock.json")
        require(sha256(raw_lock).hexdigest() == LOCK_SHA, "release lock differs")
        lock = json.loads(raw_lock)
        require(lock["version"] == VERSION and lock["neoforge"] == "21.1.266", "lock identity differs")
        jars = resolve_jars(server_zip, lock)
    require(sha256(jars[OBSERVER_JAR]).hexdigest() == OBSERVER_SHA, "observer console differs")
    # The observer's own hooks must still be the three palette paths it documents.
    observer = {entry: data for _, entry, data in iter_jar(OBSERVER_JAR, jars[OBSERVER_JAR])}
    hook = next(d for e, d in observer.items() if e.endswith("StellarPaletteMutationMixin"))
    for method in (b"getAndSet(ILjava/lang/Object;)Ljava/lang/Object;", b"set(ILjava/lang/Object;)V",
                   b"read(Lnet/minecraft/network/FriendlyByteBuf;)V"):
        require(method in hook, f"observer hook missing: {method.decode()}")

    hits, classes_scanned = {}, 0
    for name in sorted(jars):
        for origin, entry, data in iter_jar(name, jars[name]):
            classes_scanned += 1
            try:
                reasons = scan_class(data)
            except (ValueError, KeyError, IndexError, struct.error):
                reasons = ["unparseable-class"]
            if reasons:
                hits.setdefault(origin, {})[entry] = {"reasons": reasons}
    # Same scan of the native platform shows which hits are vanilla/NeoForge (reference only, not audited).
    with TemporaryDirectory(dir=OUT) as folder:
        scratch = Path(folder)
        for origin, entries in hits.items():
            top = origin.split("!")[0]
            data = jars[top]
            for inner in origin.split("!")[1:]:
                with ZipFile(io.BytesIO(data)) as archive:
                    data = archive.read(inner)
            for entry, row in entries.items():
                if row["reasons"] != ["unparseable-class"]:
                    row["bytecode"] = javap_confirm(data, entry, row["reasons"], scratch)
    rows, unreviewed = [], []
    for origin in sorted(hits):
        for entry in sorted(hits[origin]):
            key = f"{origin}::{entry}"
            decision = reviewed.get(key)
            if decision is None:
                ruled = rule_classification(hits[origin][entry])
                decision = {"classification": ruled[0], "rationale": ruled[1], "by": "rule"} if ruled else None
            elif "classification" in decision:
                decision = {**decision, "by": "review"}
            row = {"jar": origin, "class": entry, **hits[origin][entry], "decided_by": decision["by"] if decision else "",
                   "jar_sha256": sha256(jars[origin.split('!')[0]]).hexdigest(),
                   "classification": decision["classification"] if decision else "UNREVIEWED",
                   "rationale": decision["rationale"] if decision else ""}
            rows.append(row)
            if not decision:
                unreviewed.append(key)
    stale = sorted(set(reviewed) - {f"{r['jar']}::{r['class']}" for r in rows})
    hold = build_hold()
    counts = {}
    for row in rows:
        counts[row["classification"]] = counts.get(row["classification"], 0) + 1
    report = {
        "requirement": "ENERGY-03",
        "version": VERSION,
        "package_sha256": {"server": SERVER_SHA, "client": CLIENT_SHA, "lock": LOCK_SHA},
        "observer": {"jar": OBSERVER_JAR, "sha256": OBSERVER_SHA,
                     "hooks": ["LevelChunk.setBlockState", "PalettedContainer.getAndSet(I,Object)",
                               "PalettedContainer.set(I,Object)", "PalettedContainer.read(FriendlyByteBuf)"]},
        "scope": "Static constant-pool scan plus javap of every class in every locked server JAR and nested JAR. "
                 "Proves which installed code can replace or bypass observed block-state storage; it does not prove "
                 "runtime reachability, and offline region edits remain covered only by the load-time fingerprint check.",
        "locked_server_jars": len(jars),
        "classes_scanned": classes_scanned,
        "counts": dict(sorted(counts.items())),
        "unreviewed": unreviewed,
        "stale_reviews": stale,
        "sites": rows,
        "fission_void_observer": hold,
        "minecraft_runtime": "NOT RUN",
    }
    payload = (json.dumps(report, indent=1, sort_keys=True) + "\n").encode()
    OUT.mkdir(exist_ok=True)
    target = OUT / "section-writer-audit.json"
    if target.exists() and target.read_bytes() != payload and "--refresh" not in sys.argv:
        raise ValueError("Frozen audit differs; rerun with --refresh only after reviewing the change")
    target.write_bytes(payload)
    print(json.dumps({"jars": len(jars), "classes": classes_scanned, "counts": counts,
                      "unreviewed": len(unreviewed), "stale": len(stale)}))
    print(target, sha256(payload).hexdigest())
    print(OUT / HOLD_ARTIFACT, hold["artifact_sha256"])
    if unreviewed or stale:
        sys.exit(1)


if __name__ == "__main__":
    main()
