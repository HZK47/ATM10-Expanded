"""Metadata-only successors of the seven exact-pinned dependents for spawn authority 0.4.2.

Six consumers pin atmxspawnadmission [0.4.1]; Harbinger EMP pins atmxignisrematch [0.1.3.1], so it follows Ignis.
Only META-INF/neoforge.mods.toml changes (own version x.y.z.1 -> x.y.z.2 and the one exact pin).
The paid materializer 0.1.10 also pins [0.4.1]; an interim metadata-only 0.1.10.1 lets authority 0.4.2 compose before
materializer 0.1.11 (the Spider producer) is ready. 0.1.11 supersedes it.
Run: py -3.13 -B development/experiments/claude-lead216-spider-chain/consumers/build.py
"""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from runpy import run_path
import tomllib
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
EXP = ROOT / "development/experiments"
OUT = ROOT / "testing/claude-lead216-spider-chain/consumers"
PRIOR = run_path(str(EXP / "hnn-skeleton-materialization/consumer-compatibility/build.py"))
ABI, members, classes, make_successor = PRIOR["ABI"], PRIOR["members"], PRIOR["classes"], PRIOR["make_successor"]
TOML, ORIGIN_KEY = PRIOR["TOML"], PRIOR["ORIGIN_KEY"]
AUTHORITY, IGNIS, HARBINGER = "atmxspawnadmission", "atmxignisrematch", "atmxharbingeremp"
CONSUMERS = ("atmxapothicconversion", "atmxapothicstray", "atmxduplicatorpaid", "atmxmanagedmobcustody",
             "atmxspawnertiers", IGNIS, "atmxhnnmaterializer")
ORIGIN_READERS = PRIOR["ORIGIN_READERS"]
NEW_AUTHORITY = ROOT / "testing/claude-lead216-spider-chain/authority/atmx-physical-spawn-admission-0.4.2.jar"
NEW_AUTHORITY_SHA = "a678f0899ddaab4dfff7065877eaabf520fb0f35f4336b13f3a536805b51009c"
VARIANTS = ("", "-mobility-1", "-skyfall-1", "-stellar-1")


def digest(raw):
    return sha256(raw).hexdigest()


def exact_215():
    selected, archives = None, {}
    wanted = set(CONSUMERS) | {AUTHORITY, HARBINGER}
    for variant in VARIANTS:
        receipt = json.loads((ROOT / f"reference/audits/integrated-development-candidate-215{variant}.json").read_bytes())
        package = ROOT / receipt["archive_directory"]
        for name, sha in receipt["archive_sha256"].items():
            assert digest((package / name).read_bytes()) == sha, (variant, name)
        with ZipFile(package / "ATM10-Expanded-Server.zip") as server:
            lock = json.loads(server.read("release-lock.json"))
            rows = {r["mod_id"]: r for r in lock["additions"] if r.get("bundled") and r.get("server")}
            found = {}
            for mod in wanted:
                row = rows[mod]
                assert not row["client"], mod
                blob = server.read("overlay/mods/" + row["filename"])
                assert digest(blob) == row["sha256"], mod
                found[mod] = (row, blob)
        assert selected is None or {k: v[1] for k, v in found.items()} == {k: v[1] for k, v in selected.items()}
        selected = found
        archives[receipt["version"]] = receipt["archive_sha256"]
    return selected, archives


def pin_of(blob, owner, provider):
    with ZipFile(BytesIO(blob)) as jar:
        conf = tomllib.loads(jar.read(TOML).decode("utf-8-sig"))
    edge, = [d for d in conf["dependencies"][owner] if d["modId"] == provider]
    assert edge["type"] == "required" and edge["side"] == "SERVER", owner
    return edge["versionRange"]


def main():
    assert OUT.resolve() == OUT
    OUT.mkdir(parents=True, exist_ok=True)
    new_authority = NEW_AUTHORITY.read_bytes()
    assert digest(new_authority) == NEW_AUTHORITY_SHA
    selected, archives = exact_215()
    old_row, old_authority = selected[AUTHORITY]
    assert old_row["release_version"] == "0.4.1"
    old_classes, new_classes = classes(members(old_authority)), classes(members(new_authority))
    next_versions = {mod: selected[mod][0]["release_version"].rsplit(".", 1)[0] + ".2" for mod in (*CONSUMERS, HARBINGER)}
    next_versions["atmxhnnmaterializer"] = "0.1.10.1"
    next_versions[AUTHORITY] = "0.4.2"
    rebuilt, records = {}, {}
    for owner in (*sorted(CONSUMERS), HARBINGER):
        row, original = selected[owner]
        assert row["release_version"].endswith(".1") or owner == "atmxhnnmaterializer", owner
        parent = IGNIS if owner == HARBINGER else AUTHORITY
        before = selected[parent][0]["release_version"]
        assert pin_of(original, owner, parent) == f"[{before}]", owner
        if owner == HARBINGER:
            pold, pnew = classes(members(selected[IGNIS][1])), classes(members(rebuilt[IGNIS]))
            assert pold == pnew
        else:
            pold, pnew = old_classes, new_classes
        caller = members(original)
        used_classes, used_members = ABI["check_symbols"](pold, pnew, classes(caller).values())
        if owner == "atmxspawnertiers":
            method = ("method", "publishApothicSpawn",
                      "(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/world/level/block/entity/BlockEntity;Lnet/minecraft/world/entity/Entity;)Z")
            authority_type = "dev/atmx/spawnadmission/SpawnAdmission"
            mixin = caller["dev/atmx/spawnertiers/mixin/SharedPublicationMixin.class"]
            assert b"Ldev/atmx/spawnadmission/SpawnAdmission;" in mixin and b"publishApothicSpawn" in mixin
            assert old_classes[authority_type].members[method] == new_classes[authority_type].members[method]
        elif owner in ORIGIN_READERS:
            assert any(ORIGIN_KEY in raw for name, raw in caller.items() if name.endswith(".class")), owner
        else:
            assert used_classes or used_members, owner
        pin = f"[{next_versions[parent]}]"
        content = make_successor(original, owner, row["release_version"], next_versions[owner], parent, f"[{before}]", pin)
        again = make_successor(original, owner, row["release_version"], next_versions[owner], parent, f"[{before}]", pin)
        assert content == again, owner
        assert pin_of(content, owner, parent) == pin
        tag = row["filename"].removesuffix("-" + row["release_version"] + ".jar")
        assert tag != row["filename"]
        target = OUT / f"{tag}-{next_versions[owner]}.jar"
        if target.exists():
            assert target.read_bytes() == content, target
        else:
            target.write_bytes(content)
        rebuilt[owner] = content
        records[owner] = {"mod_id": owner, "version": next_versions[owner], "path": target.relative_to(ROOT).as_posix(),
                          "sha256": digest(content), "prior_version": row["release_version"], "prior_sha256": row["sha256"],
                          "dependency": parent, "dependency_range": pin, "changed_members": [TOML],
                          "unchanged_class_references": used_classes, "unchanged_method_and_field_references": used_members}
    report = {"requirements": ["BIO-02", "BIO-03"], "integrated_215_server_archives": archives,
              "authority": {"version": "0.4.2", "sha256": NEW_AUTHORITY_SHA, "prior_sha256": old_row["sha256"]},
              "metadata_successors": records, "minecraft_launched": False,
              "source_sha256": {p.name: digest(p.read_bytes()) for p in sorted(HERE.iterdir()) if p.is_file()}}
    raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    out = OUT / "verification.json"
    if out.exists():
        assert out.read_bytes() == raw, "Receipt changed"
    else:
        out.write_bytes(raw)
    for owner, rec in records.items():
        print(owner, rec["version"], rec["dependency_range"], rec["sha256"])
    print("verification.json", digest(raw))


if __name__ == "__main__":
    main()
