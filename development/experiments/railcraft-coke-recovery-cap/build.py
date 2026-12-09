"""Verify the isolated shared Coke Oven recovery cap against exact Integrated.199."""
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from runpy import run_path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
IO = run_path(str(SOURCE.parent / "paid-water-separator/build.py"))
ROOT = IO["ROOT"]
check, require, invoke, method, publish = (IO[key] for key in ("check", "require", "invoke", "split", "publish"))
OUT = ROOT / "testing/railcraft-coke-recovery-cap-build"
RAIL = "railcraft-reborn-1.21.1-1.2.17.jar"
CREATE = "create-1.21.1-6.0.10.jar"
PROVIDERS = {
    RAIL: "84259653468625c06ef46e0ef837afc87a0af4cd96fd9b10f8cd8da5b4830d9e",
    CREATE: "ef87fe5709f1ba1f5b8bb20a2925b5afb4669e178fd6d8bf10c167759eefe37a",
    "kubejs-neoforge-2101.7.2-build.381.jar": "e4539156a6e93badf140d050306d2b4d7975037541b3c51f746cf78bf6fe14a2",
}
CRUSH = "data/railcraft/recipe/crusher/crushing_coke_oven_bricks.json"
CRAFT = "data/railcraft/recipe/coke_oven_bricks.json"
WASH = "data/create/recipe/splashing/sand.json"
CLAY = "data/minecraft/recipe/clay.json"
DESTINATION = "kubejs/" + CRUSH
NATIVE = {
    CRUSH: "bf649c681adf7b4aa6d988aa58e59772063bf185a2a73c7e5a3fea803493af65",
    CRAFT: "5b615b4a8bf6898a3fd537dc88d88dae445a0b53b0c956a82079247188279053",
    WASH: "1c6e4ad55c3239696c7c735324743c7ccc18226b332c613fb6d5ec2490f24010",
    CLAY: "0633ddcc7b0ceba789e67092f8312a1ff86e7f5315593f929c74389483a3e1b0",
}
EMBEDDED = {
    "META-INF/jarjar/ponder-neoforge-1.0.82+mc1.21.1.jar": "0cf4611ad853042b689ac386184c5bbe02950efcffddb49e5f604e82baddb0dc",
    "META-INF/jarjar/Registrate-MC1.21-1.3.0+67.jar": "510f4041c41739f1d8ea8850ab8364d3e3a5fada8529beed5d9f479e2523db52",
    "META-INF/jarjar/flywheel-neoforge-1.21.1-1.0.6.jar": "31dda15c205eb596d3b3449ef03f6af7363a6cd35b3da4bfe916b304f9e5337e",
}
STAIR = "kubejs/data/railcraft/recipe/crusher/crushing_brick_stairs.json"
STAIR_PIN = "560d4d533afdc0fb43dd1b72708890b62015dcead8d3dfcb7c467d2882506fef"
RESULT = "PASS native Crusher codec manager, independent maximum Sand rolls, native wash and finite lot"
OVERRIDE_ID = "railcraft:crusher/crushing_coke_oven_bricks"
IDS = re.compile(rb"railcraft:(?:coke_oven_bricks|crusher/crushing_coke_oven_bricks)|create:splashing/sand")


def digest(raw):
    return sha256(raw).hexdigest()


def scan_overlay(archive):
    for member in archive.namelist():
        require(not member.endswith(tuple(NATIVE)), "Another overlay already owns an audited native recipe: " + member)
        if "kubejs/" in member and member.endswith(".js"):
            require(not IDS.search(archive.read(member)), "An existing script mentions an audited recipe or item: " + member)


def verify_profiles():
    profiles = {}
    for suffix in ("", "-mobility.1", "-skyfall.1", "-stellar.1"):
        version = "0.1.0-dev.integrated.199" + suffix
        receipt = ROOT / "reference/audits" / f"integrated-development-candidate-199{suffix.replace('.', '-')}.json"
        record = json.loads(receipt.read_bytes())
        folder = ROOT / "testing/packaged-candidates" / version
        client, server = (folder / f"ATM10-Expanded-{side}.zip" for side in ("Client", "Server"))
        require(record["version"] == version and ROOT / record["archive_directory"] == folder, "Expected profile receipt")
        for path in (client, server):
            check(path, record["archive_sha256"][path.name])
        with ZipFile(client) as c, ZipFile(server) as s:
            raw = s.read("release-lock.json")
            prefix = "overrides/atm10-expanded/"
            require(digest(raw) == record["shared_lock_sha256"] and c.read(prefix + "release-lock.json") == raw,
                    "Selected pair does not share its exact lock")
            lock = json.loads(raw)
            require((lock["version"], lock["minecraft"], lock["neoforge"]) == (version, "1.21.1", "21.1.266"),
                    "Unexpected exact game/loader")
            require(PROVIDERS.items() <= IO["locked_jars"](lock).items(), "Native provider selection changed")
            for archive in (c, s):
                scan_overlay(archive)
            original_stairs = s.read("overlay/" + STAIR)
            require(digest(original_stairs) == STAIR_PIN and c.read(prefix + "overlay/" + STAIR) == original_stairs,
                    "Previously selected Brick Stairs guard changed")
        profiles[version] = {"archive_sha256": record["archive_sha256"], "lock_sha256": record["shared_lock_sha256"]}
    return profiles


def read_stock(rail, create):
    check(IO["EXTRA"], "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd")
    with ZipFile(rail) as rc, ZipFile(create) as cr, ZipFile(IO["EXTRA"]) as vanilla:
        stock = {CRUSH: rc.read(CRUSH), CRAFT: rc.read(CRAFT), WASH: cr.read(WASH), CLAY: vanilla.read(CLAY)}
    require({member: digest(body) for member, body in stock.items()} == NATIVE, "Exact native recipe resources changed")
    return stock


def verify_recipe(stock, overlay):
    original = json.loads(stock[CRUSH])
    candidate = json.loads(overlay)
    require({k: v for k, v in original.items() if k != "outputs"} == {k: v for k, v in candidate.items() if k != "outputs"},
            "Recipe ID-associated input, codec and metadata must retain the original fields")
    require(original["type"] == "railcraft:crusher" and original["ingredient"] == {"item": "railcraft:coke_oven_bricks"},
            "Only the exact native Coke Oven item may be crushed by this recipe")
    require(original["outputs"][:2] == candidate["outputs"][:2] and original["outputs"][:2] == [
        {"count": 3, "probability": 1.0, "result": {"item": "minecraft:brick"}},
        {"probability": 0.5, "result": {"item": "minecraft:brick"}},
    ], "Exact original fired Brick rolls are required")
    for recipe, count, probability in ((original, 4, 0.25), (candidate, 2, 0.5)):
        require(recipe["outputs"][2:] == [{"probability": probability, "result": {"item": "minecraft:sand"}}] * count,
                "Expected independent single-Sand rolls")
    craft, clay, wash = (json.loads(stock[resource]) for resource in (CRAFT, CLAY, WASH))
    require(craft["pattern"] == ["aba", "bcb", "aba"] and craft["key"] == {
        "a": {"item": "minecraft:sand"}, "b": {"item": "minecraft:brick"}, "c": {"item": "minecraft:clay"},
    } and craft["result"] == {"count": 2, "id": "railcraft:coke_oven_bricks"}, "Original Coke Oven recipe changed")
    require(clay["pattern"] == ["##", "##"] and clay["key"] == {"#": {"item": "minecraft:clay_ball"}}
            and clay["result"] == {"count": 1, "id": "minecraft:clay"}, "Original Clay bill changed")
    require(wash == {"type": "create:splashing", "ingredients": [{"item": "minecraft:sand"}],
                     "results": [{"chance": 0.25, "id": "minecraft:clay_ball"}]}, "Original bounded Sand washing changed")
    return {name: sand_stats(recipe["outputs"][2:]) for name, recipe in (("native", original), ("capped", candidate))}


def sand_stats(rolls):
    chances = [Fraction(str(row["probability"])) for row in rolls]
    distribution = [Fraction(1)]
    for chance in chances:
        distribution = [old * (1 - chance) + previous * chance for old, previous in
                        zip((*distribution, Fraction(0)), (Fraction(0), *distribution), strict=True)]
    mean = sum(i * fraction for i, fraction in enumerate(distribution))
    variance = sum((i - mean) ** 2 * fraction for i, fraction in enumerate(distribution))
    return {"mean": float(mean), "variance": float(variance), "per_crush_max": len(chances),
            "full_lot_max": 2 * len(chances), "probability_by_sand_count": [float(p) for p in distribution]}


def verify_native(rail, create):
    bytecode = invoke("javap", "-p", "-c", "-classpath", rail, "mods.railcraft.world.module.CrusherModule")
    find = method(bytecode, "private java.util.Optional<net.minecraft.world.item.crafting.RecipeHolder<"
                  "mods.railcraft.world.item.crafting.CrusherRecipe>> getRecipe(")
    roll = method(bytecode, "private java.util.List<net.minecraft.world.item.ItemStack> pollOutputs(")
    deposit = method(bytecode, "protected boolean craftAndPush();")
    require(all(marker in find for marker in ("RailcraftRecipeTypes.CRUSHING:", "RecipeManager.getRecipeFor:"))
            and roll.index("List.iterator:") < roll.index("RandomSource.nextDouble:")
            < roll.index("CrusherOutput.probability:") < roll.index("ArrayList.add:"),
            "Original native manager or individual roll path differs")
    require(all(marker in deposit for marker in ("pollOutputs:", "AdvancedContainer.copyOf:", "List.forEach:"))
            and deposit.index("List.forEach:") < deposit.index("CrusherRecipe.getIngredients:"),
            "Native output fit/publish and input settlement changed")
    tick = method(bytecode, "public void serverTick();")
    gate = method(bytecode, "protected boolean doProcessStep();")
    wash = invoke("javap", "-p", "-c", "-classpath", create,
                  "com.simibubi.create.content.kinetics.fan.processing.SplashingRecipe")
    match = method(wash, "public boolean matches(net.minecraft.world.item.crafting.SingleRecipeInput,")
    require(all(marker in match for marker in ("SingleRecipeInput.isEmpty:", "Field ingredients:", "Ingredient.test:"))
            and "iconst_1" in method(wash, "protected int getMaxInputCount();"),
            "Detached Create input predicate diverges from its exact native splashing caller")
    require(re.search(r"bipush\s+80\s+\d+: iconst_0\s+\d+: invokeinterface.*IEnergyStorage.extractEnergy:", tick)
            and re.search(r"sipush\s+1280\s+\d+: if_icmple", gate), "Native energy payment or threshold changed")


def fixture(work, rail, create, stock):
    dependencies = []
    with ZipFile(create) as jar:
        for path, pin in EMBEDDED.items():
            raw = jar.read(path)
            require(digest(raw) == pin, "Create detached dependency differs")
            dep = work / Path(path).name
            dep.write_bytes(raw)
            dependencies.append(dep)
    fixtures = {}
    for member, raw in stock.items():
        fixtures[member] = work / Path(member).name
        fixtures[member].write_bytes(raw)
    cp = os.pathsep.join((IO["classpath"](work), *(p.as_posix() for p in (rail, create, *dependencies))))
    inputs = (SOURCE / "CokeRecoveryFixture.java", fixtures[CRUSH], SOURCE / DESTINATION, fixtures[CRAFT], fixtures[CLAY], fixtures[WASH])
    args = work / "fixture.args"
    args.write_text(f'-Xmx256m\n--class-path "{cp}"\n' + "".join(f'"{p.as_posix()}"\n' for p in inputs), encoding="utf-8")
    result = invoke("java", "@" + str(args), cwd=work)
    require(RESULT in result, "Detached native verification completion marker missing")


def main():
    require(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Expected isolated local output")
    overlay = (SOURCE / DESTINATION).read_bytes()
    profiles = verify_profiles()
    rail, create = (ROOT / "downloads/ServerFiles-8.6/mods" / item for item in (RAIL, CREATE))
    for path in (rail, create):
        check(path, PROVIDERS[path.name])
    stock = read_stock(rail, create)
    bounds = verify_recipe(stock, overlay)
    require(bounds["native"]["mean"] == bounds["capped"]["mean"] == 1
            and bounds["capped"]["variance"] == 0.5 and bounds["native"]["variance"] == 0.75,
            "Expected original mean and tighter predictable variance")
    require(bounds["native"]["full_lot_max"] == 8 and bounds["capped"]["full_lot_max"] == 4,
            "Both named maximum inlet/output envelopes must be recorded")
    verify_native(rail, create)
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="coke-capped-", dir=OUT) as folder:
        fixture(Path(folder), rail, create, stock)
    report = {
        "schema": 1, "requirements": ["RES-02", "REPL-02", "T-REPL-03"], "profile_pairs": profiles, "side": "both",
        "override": OVERRIDE_ID, "native_recipe_sha256": NATIVE, "providers_sha256": PROVIDERS | EMBEDDED,
        "inherited_stairs_sha256": STAIR_PIN, "overlay_sha256": {DESTINATION: digest(overlay)},
        "sand_outcomes": bounds, "native_time_ticks": 200, "native_eligible_tick_debit_fe": 80, "native_progress_requires_stored_fe_above": 1280,
        "full_lot_material_envelope": {
            "inputs": {"brick": 4, "sand": 4, "clay_ball_equivalents": 4, "coke_oven_output": 2},
            "maximum_crushed_outputs": {"brick": 8, "sand": 4},
            "maximum_clay_balls_per_consumed_sand": 1,
            "minimum_external_clay_balls_if_recovered_sand_restores_original_sand": 4,
        },
        "detached_native_fixture": RESULT, "minecraft_launched": False,
        "source_sha256": {p.relative_to(SOURCE).as_posix(): digest(p.read_bytes()) for p in SOURCE.rglob("*") if p.is_file()},
    }
    raw = (json.dumps(report, sort_keys=True, indent=2) + "\n").encode()
    publish(OUT / "verification.json", raw)
    print(digest(overlay), DESTINATION)
    print(digest(raw), (OUT / "verification.json").relative_to(ROOT))
    print(RESULT)


if __name__ == "__main__":
    main()
