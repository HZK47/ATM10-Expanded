"""Exact metadata editing and detached ABI comparison for the Oak carrier closure."""

from copy import copy, deepcopy
from hashlib import sha256
from io import BytesIO
import re
import tomllib
from zipfile import ZipFile

from binary_abi import check_symbols, links

META = "META-INF/neoforge.mods.toml"


def retarget(text, owner, previous, version, updates, substitute):
    expected = deepcopy(tomllib.loads(text))
    (mod,) = expected["mods"]
    if mod["modId"] != owner or mod["version"] != previous:
        raise ValueError(f"Original manifest identity changed: {owner}")
    mod["version"] = version
    found = set()
    for row in expected.get("dependencies", {}).get(owner, []):
        target = row["modId"]
        if target in updates:
            old_range, new_range = updates[target]
            if target in found or row.get("versionRange") != old_range:
                raise ValueError(f"Original dependency changed: {owner} -> {target}")
            row["versionRange"] = new_range
            found.add(target)
    if found != updates.keys():
        raise ValueError(f"Dependency was not found: {owner}")

    sections = re.split(r"(?m)(?=^\[\[)", text)
    for idx, section in enumerate(sections):
        if section.startswith("[[mods]]"):
            sections[idx] = substitute(section, "version", previous, version)
        elif section.startswith(f"[[dependencies.{owner}]]"):
            (row,) = tomllib.loads(section)["dependencies"][owner]
            if row["modId"] in updates:
                old_range, new_range = updates[row["modId"]]
                sections[idx] = substitute(section, "versionRange", old_range, new_range)
    result = "".join(sections)
    if tomllib.loads(result) != expected:
        raise ValueError(f"Unrelated manifest fields changed: {owner}")
    return result


def rewrite_jar(raw, owner, previous, version, updates, substitute):
    output = BytesIO()
    with ZipFile(BytesIO(raw)) as source:
        names = source.namelist()
        if len(set(names)) != len(names) or META not in names or any(
            name.upper().startswith("META-INF/") and name.upper().endswith((".SF", ".RSA", ".DSA", ".EC"))
            for name in names
        ):
            raise ValueError(f"Signed or unexpected project artifact: {owner}")
        updated = retarget(source.read(META).decode("utf-8"), owner, previous, version, updates, substitute)
        with ZipFile(output, "w") as result:
            result.comment = source.comment
            for member in source.infolist():
                data = updated.encode("utf-8") if member.filename == META else source.read(member)
                result.writestr(copy(member), data)
        payload = output.getvalue()
        with ZipFile(BytesIO(payload)) as result:
            if result.testzip() is not None or result.namelist() != names:
                raise ValueError(f"Invalid successor artifact: {owner}")
            changed = {name for name in names if result.read(name) != source.read(name)}
            if changed != {META}:
                raise ValueError(f"Unexpected member changes: {owner}, {sorted(changed)}")
            member_hashes = {name: sha256(source.read(name)).hexdigest() for name in names if name != META}
    return payload, member_hashes


def definitions(jars):
    result = {}
    for raw in jars:
        with ZipFile(BytesIO(raw)) as jar:
            for name in jar.namelist():
                if name.endswith(".class") and not name.startswith("META-INF/versions/"):
                    parsed = links(jar.read(name))
                    if parsed.name in result:
                        raise ValueError(f"Duplicate ABI class: {parsed.name}")
                    result[parsed.name] = parsed
    return result


def verify_abi(old_roots, new_roots, consumers):
    before, after = definitions(old_roots), definitions(new_roots)
    private, abstract = 0x0002, 0x0400
    for name, old in before.items():
        new = after.get(name)
        if new is None or (old.parent, old.interfaces, old.access) != (new.parent, new.interfaces, new.access):
            raise ValueError(f"Prior provider class shape changed: {name}")
        for signature, access in old.members.items():
            if access & private or signature[1] == "<clinit>":
                continue
            if new.members.get(signature) != access:
                raise ValueError(f"Prior exposed provider ABI changed: {name} {signature}")
        if any(access & abstract and signature not in old.members for signature, access in new.members.items()):
            raise ValueError(f"Unexpected new abstract member: {name}")
    classes_seen, members_seen, per_jar = set(), set(), {}
    for filename, raw in consumers.items():
        used_classes, used_members = check_symbols(before, after, definitions((raw,)).values())
        classes_seen.update(used_classes)
        members_seen.update(map(tuple, used_members))
        if used_classes or used_members:
            per_jar[filename] = {"class_references": len(used_classes), "member_references": len(used_members)}
    return {
        "status": "PASSED",
        "prior_provider_classes_preserved": len(before),
        "new_provider_class_count": len(after) - len(before),
        "consumer_project_jars_checked": len(consumers),
        "requiring_provider_jars": per_jar,
        "distinct_consumed_classes": len(classes_seen),
        "distinct_consumed_members": len(members_seen),
        "scope": "Prior exposed provider signatures and non-provider compiled project consumers. Metadata-only successors retain each non-manifest member byte. Live loader and Mixin application are separate.",
    }
