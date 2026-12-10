"""Relocate private Oak settlement classes to remove the Java split package."""
import json
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_release import sha256, write_zip

NAME = "atmx-colony-paid-delivery-0.1.17.jar"
SOURCE = ROOT / "testing/colony-oak-ack-exact-saved-request-build" / NAME
DESTINATION = SOURCE.parent / "module-isolation" / NAME
OLD = b"dev/atmx/colonyrequest/OakNativeAckSaved"
NEW = b"dev/atmx/colonyrequest/settlement/OakNativeAckSaved"
MEMBERS = {
    OLD.decode() + ".class", OLD.decode() + "$Stores.class",
    "dev/atmx/colonyrequest/settlement/OakNativeAck.class",
    "dev/atmx/colonyrequest/settlement/mixin/OakPostBoxAckMixin.class",
}
CONSTANT_SIZE = {3: 4, 4: 4, 5: 8, 6: 8, 7: 2, 8: 2, 9: 4, 10: 4, 11: 4,
                 12: 4, 15: 3, 16: 2, 17: 4, 18: 4, 19: 2, 20: 2}


def relocate(data):
    assert data.startswith(b"\xca\xfe\xba\xbe")
    count, = struct.unpack_from(">H", data, 8)
    result = bytearray(data[:10])
    pos, index = 10, 1
    while index < count:
        tag = data[pos]
        result.append(tag)
        pos += 1
        if tag == 1:
            length, = struct.unpack_from(">H", data, pos)
            value = data[pos + 2:pos + 2 + length].replace(OLD, NEW)
            result.extend(struct.pack(">H", len(value)))
            result.extend(value)
            pos += 2 + length
        else:
            length = CONSTANT_SIZE[tag]
            result.extend(data[pos:pos + length])
            pos += length
        index += 2 if tag in (5, 6) else 1
    result.extend(data[pos:])
    assert NEW in result and OLD not in result
    return bytes(result)


def main():
    receipt = SOURCE.parent / "build-result.json"
    assert sha256(SOURCE) == json.loads(receipt.read_bytes())["artifact_sha256"]
    with ZipFile(SOURCE) as archive:
        entries = {name: archive.read(name) for name in archive.namelist() if not name.endswith("/")}
    assert {name for name, data in entries.items() if OLD in data} == MEMBERS
    for name in MEMBERS:
        entries[name.replace(OLD.decode(), NEW.decode())] = relocate(entries.pop(name))
    assert all(not name.startswith("dev/atmx/colonyrequest/") or
               "/" in name.removeprefix("dev/atmx/colonyrequest/") for name in entries)
    DESTINATION.parent.mkdir(exist_ok=True)
    if DESTINATION.exists():
        with ZipFile(DESTINATION) as archive:
            if {name: archive.read(name) for name in archive.namelist()} != entries:
                raise ValueError("The frozen relocated artifact differs from this rebuild.")
    else:
        write_zip(DESTINATION, entries)
    print(f"{sha256(DESTINATION)}  {DESTINATION}")


if __name__ == "__main__":
    main()
