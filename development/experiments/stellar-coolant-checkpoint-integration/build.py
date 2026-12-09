"""Assemble the dedicated Stellar owner console with scoped coolant custody."""

from hashlib import sha256
import json
from pathlib import Path
import re
from runpy import run_path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from verify_compile import ROOT, SOURCE, TESTING, compile_sources


BASE = "atmx-stellar-owner-console-0.2.70.jar"
BASE_SHA256 = "af45e5a8318cf638ba81d00d172aa8c7833578f8a16f8ded5cf5330f8ebb7688"
MMR = "modular_machinery_reborn-1.21.1-3.0.27.jar"
OUTPUT = "atmx-stellar-owner-console-0.2.71.jar"
CONFIG = "atmxstellarcoolantcustody.mixins.json"
MODS = "META-INF/neoforge.mods.toml"
BUILD = TESTING / "stellar-coolant-checkpoint-build"
MMR_PACKAGE = "es.degrassi.mmreborn.common."
COOLANT_PACKAGE = "dev.atmx.coolantcustody.mixin."


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_members(path):
    with ZipFile(path) as jar:
        names = jar.namelist()
        if len(names) != len(set(names)) or jar.testzip() is not None:
            raise ValueError(f"Duplicate or damaged JAR member in {path.name}")
        return {name: jar.read(name) for name in names if not name.endswith("/")}


def bytecode(javap, path, name, flags=("-p", "-c", "-s")):
    return subprocess.check_output([str(javap), *flags, "-classpath", str(path), name],
                                   encoding="utf-8", timeout=30)


def native_methods(code):
    sections = re.split(r"\n  (?=\S)", code)
    result = {}
    for section in sections:
        header = section.splitlines()[0]
        descriptor = re.search(r"^\s*descriptor: (\S+)$", section, flags=re.MULTILINE)
        method = re.search(r"([.\w$]+)\([^;]*\)", header)
        if descriptor and method:
            result[method[1].split(".")[-1] + descriptor[1]] = section
    return result


def check_targets(javap, parents, classes):
    config = json.loads((SOURCE / CONFIG).read_bytes())
    bindings = {
        "CoolantAutoInputCustodyMixin": (MMR, MMR_PACKAGE + "entity.FluidInputHatchEntity", (
            "tickAutoInput()V",
        )),
        "CoolantHatchCustodyMixin": (MMR, MMR_PACKAGE + "entity.base.FluidTankEntity", (
            "loadAdditional(Lnet/minecraft/nbt/CompoundTag;Lnet/minecraft/core/HolderLookup$Provider;)V",
            "setTank(Les/degrassi/mmreborn/common/manager/handler/FluidHandler;)V",
            "setControllerPos(Lnet/minecraft/core/BlockPos;)V",
            "tickInventory()V",
            "lambda$new$0(Lnet/minecraft/core/BlockPos;)V",
            "lambda$loadAdditional$7(Lnet/minecraft/core/BlockPos;)V",
        )),
        "CoolantHybridTankCustodyMixin": (MMR, MMR_PACKAGE + "manager.handler.slot.HybridTank", (
            "getFluid()Lnet/neoforged/neoforge/fluids/FluidStack;",
            "getFluidInTank(I)Lnet/neoforged/neoforge/fluids/FluidStack;",
            "fill(Lnet/neoforged/neoforge/fluids/FluidStack;Lnet/neoforged/neoforge/fluids/capability/IFluidHandler$FluidAction;)I",
            "drain(ILnet/neoforged/neoforge/fluids/capability/IFluidHandler$FluidAction;)Lnet/neoforged/neoforge/fluids/FluidStack;",
            "recipeExtract(J)V",
            "recipeInsert(Lnet/minecraft/world/level/material/Fluid;JLnet/minecraft/nbt/CompoundTag;)V",
        )),
        "CoolantSlotCustodyMixin": (MMR, MMR_PACKAGE + "manager.handler.slot.AbstractSlot", (
            "getValue()Ljava/lang/Object;",
            "setValue(Ljava/lang/Object;)V",
        )),
        "StellarCoolantPaymentCustodyMixin": (BASE, "dev.atmx.stellar.commissioning.StellarNativeFuelIntake", (
            "holdsExactDose(Lnet/minecraft/world/level/block/entity/BlockEntity;"
            "Ldev/atmx/stellar/commissioning/StellarNativeFuelIntake$Dose;)Z",
        )),
    }
    if set(config["server"]) != bindings.keys() or config["package"] + "." != COOLANT_PACKAGE or not config["required"]:
        raise ValueError("The dedicated coolant Mixin membership differs")
    proven = {}
    for patch, (provider, target, methods) in bindings.items():
        actual = native_methods(bytecode(javap, parents[provider], target))
        own = bytecode(javap, classes, COOLANT_PACKAGE + patch, ("-p", "-v"))
        for method in methods:
            if method not in actual or method not in own:
                raise ValueError(f"{patch} cannot link its exact selected target {method}")
            if method.startswith("lambda$") and actual[method].count(
                    "Level.getBlockEntity:(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/world/level/block/entity/BlockEntity;") != 1:
                raise ValueError(f"{patch} has an unexpected controller listener call site")
        proven[target] = list(methods)
    return proven


def write_candidate(path, members):
    with ZipFile(path, "w", compression=ZIP_DEFLATED, compresslevel=9) as jar:
        for name, content in sorted(members.items()):
            entry = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            jar.writestr(entry, content, compress_type=ZIP_DEFLATED, compresslevel=9)


def publish_file(path, data):
    if path.exists():
        if path.is_symlink() or path.read_bytes() != data:
            raise ValueError(f"Would replace an existing build output at {path}")
    else:
        with path.open("xb") as output:
            output.write(data)


def main():
    if BUILD.resolve() != BUILD:
        raise ValueError("Expected the isolated Stellar coolant build directory")
    BUILD.mkdir(exist_ok=True)
    compiler = run_path(str(ROOT / "development/experiments/paid-water-separator/build.py"))
    with TemporaryDirectory(prefix="assemble-", dir=BUILD) as directory:
        work = Path(directory)
        classes, providers = compile_sources(work, compiler, detached=True)
        providers = {path.name: path for path in providers}
        if digest(providers[BASE]) != BASE_SHA256:
            raise ValueError("Unexpected Stellar owner console parent")
        proven = check_targets(compiler["JAVAC"].with_name("javap.exe"), providers, classes)
        members = read_members(providers[BASE])
        new_classes = {
            path.relative_to(classes).as_posix(): path.read_bytes()
            for path in classes.rglob("*.class") if not path.name.startswith("CoolantRecoveryFixture")
        }
        if (new_classes.keys() | {CONFIG}) & members.keys():
            raise ValueError("A coolant class or Mixin config would replace an inherited resource")
        native_meta = members[MODS]
        if native_meta.count(b'version="0.2.70"') != 1:
            raise ValueError("Unexpected Stellar version metadata")
        members[MODS] = (native_meta.replace(b'version="0.2.70"', b'version="0.2.71"').rstrip()
                         + b'\n\n[[mixins]]\nconfig="atmxstellarcoolantcustody.mixins.json"\n')
        members[CONFIG] = (SOURCE / CONFIG).read_bytes()
        members.update(new_classes)
        jar = work / OUTPUT
        write_candidate(jar, members)
        if read_members(jar) != members:
            raise ValueError("Assembled Stellar console differs from the verified members")
        receipt = {
            "requirements": ["ENERGY-03"],
            "profile": "0.1.0-dev.integrated.194-stellar.1",
            "artifact": OUTPUT,
            "artifact_sha256": digest(jar),
            "source_sha256": {file.relative_to(SOURCE).as_posix(): digest(file) for file in sorted(
                (*SOURCE.glob("*.java"), *SOURCE.glob("*.py"), SOURCE / CONFIG,
                 SOURCE / "fixture/CoolantRecoveryFixture.java"))},
            "providers_sha256": {name: digest(path) for name, path in sorted(providers.items())},
            "mixin_target_descriptors": proven,
            "new_runtime_entries": sorted((*new_classes.keys(), CONFIG)),
            "detached_result": "PASS native coolant journal, split saves, durable handoff, and worker observation",
            "runtime_mixin_application": "UNVERIFIED",
            "minecraft_launched": False,
        }
        publish_file(BUILD / OUTPUT, jar.read_bytes())
        publish_file(BUILD / "verification.json", (json.dumps(receipt, indent=2) + "\n").encode("utf-8"))
    print(f"{BUILD / OUTPUT} {receipt['artifact_sha256']}")


if __name__ == "__main__":
    main()
