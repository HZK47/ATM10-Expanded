"""Reproduce the exact Prismarine fuel hold against all four Integrated.209 profiles."""
from hashlib import sha256
import json
import os
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
IO = run_path(str(SOURCE.parent / "paid-water-separator/build.py"))
ROOT, check, require, invoke, method, publish = (
    IO[key] for key in ("ROOT", "check", "require", "invoke", "split", "publish")
)
OUT = ROOT / "testing/iron-furnaces-prismarine-fuel-hold-build"
RELEASE = "0.1.0-dev.integrated.209"
PROFILES = {
    "": ("6856eb355909340e2235cacb6f2023bf05da46acf478018123c53e92f4dcea6f",
         "ede209c78f0ce974bed27c058dc1469f8c26e72b4b5d91ac4267ca2265b53f9b",
         "17cc585751e62998ad68ac5886ea1a647e28260fc36c270932918a105706d7ef"),
    "-mobility.1": ("432ebc39b461edb449a40542d32d2999f6dc93d3c2232a56de6d1d113ca90e87",
                    "d921589772f7b5bf93b8d4d47a0aee82a20a1bea48173d9752f86ea8dd366aa1",
                    "832ec2bb1dc94b04943831d65c93cc1b9d8b5ec0774718977c2c64216bef9e60"),
    "-skyfall.1": ("1d52df65cba22abf283308ccdd0bfbcf83ceef566165678d89a04443fb897397",
                   "35034592ddc99a9c3e5437baaae075c1b4bf4ade2c956c0c2146c59a9d7fcb62",
                   "512463e59dc3677ce8fcbfaf1a06a52956f9de09addc63ca6df26a0fc731d49c"),
    "-stellar.1": ("df13d512b7d24f260c86999886825783aa257a5c5e5230eba0b77c5a6e428a74",
                    "f9e5cd6510f021be196f5d1894dad13d2e01957253b79fbbd44f4262d0a01ed8",
                    "0816aaa4ad3b5e5bc15407d0d7694236cd7377fd6f1f8e9a9744f4a45ba5bd01"),
}
IRON = "ironfurnaces-neoforge-1.21.1-4.3.2.jar"
KUBE = "kubejs-neoforge-2101.7.2-build.381.jar"
RHINO = "rhino-2101.2.8-build.91.jar"
GUARD = "atmx-iron-furnace-fuel-0.1.0.jar"
MALUM = "malum-1.21.1-1.8.2.jar"
IE = "ImmersiveEngineering-1.21.1-12.4.2-194.jar"
PROVIDERS = {
    IRON: "97c0d7c323fda4aa852fdce69bf1250a40323bb9d34ef6c87790e07334d1c2de",
    KUBE: "e4539156a6e93badf140d050306d2b4d7975037541b3c51f746cf78bf6fe14a2",
    RHINO: "1d53d962aa4dac54bcbb4f998c1845980cf194318f1d6b1580ea6ac15cce5ef3",
    GUARD: "28b78cbcaa2ac24345320cfb1858e9e87f683adb8936e87b7e70a689f6a4426c",
    MALUM: "38f4fa53e8da9e3d67aa5f54f98fd7c83cb342f0463ce5c63a6864229c88efa8",
    IE: "45942985a4a4aebf265b8e22a0c54a96208637471f36f2532ff5d4911322debc",
}
STOCK_FUELS = "data/ironfurnaces/recipe/generator_blasting/"
TARGET = "ironfurnaces:generator_blasting/prismarine"
DEST = "kubejs/server_scripts/atm10expanded/iron_furnaces_prismarine_fuel_hold.js"
STOCK_PIN = "a255604ee84a6c3ddcc14b53189895292d06548e6791e1ba4e75f3ef98309b81"
OVERLAYS = {
    "kubejs/" + STOCK_FUELS + "prismarine.json": "c4ef0522c34d47025567ab2d180c8d63e55d2a2b3e27a8050096f2a125fb6249",
    "kubejs/" + STOCK_FUELS + "quartz.json": "15fb4420dc93c4341a95ee1ab10439aae49e1b7d238d6889c377baf8ac7cb639",
}
MALUM_RECIPE = "data/malum/recipe/spirit_transmutation/prismarine_from_clay.json"
MALUM_PIN = "e8f53dcd30ad16021881d5b66aa85bc8858bb056e333ef539b737e65606bb5bf"
RESULT = "PASS exact Rhino and KubeJS ID filter, 12 native fuel codecs, stale-cache rejection and paid-burn continuity"


def digest(raw):
    return sha256(raw).hexdigest()


def inputs(work):
    files = {jar: ROOT / "downloads/ServerFiles-8.6/mods" / jar for jar in (IRON, KUBE, RHINO, IE)}
    files[MALUM] = ROOT / "downloads/candidates" / MALUM
    for name, path in files.items():
        check(path, PROVIDERS[name])
    files[GUARD] = work / GUARD
    profile_pins, overrides = {}, {}
    for suffix, (client_pin, server_pin, lock_pin) in PROFILES.items():
        version = RELEASE + suffix
        folder = ROOT / "testing/packaged-candidates" / version
        client, server = (folder / f"ATM10-Expanded-{side}.zip" for side in ("Client", "Server"))
        check(client, client_pin)
        check(server, server_pin)
        with ZipFile(client) as c, ZipFile(server) as s:
            lock_raw = s.read("release-lock.json")
            client_root = "overrides/atm10-expanded/"
            require(digest(lock_raw) == lock_pin and c.read(client_root + "release-lock.json") == lock_raw,
                    "Paired lock differs")
            lock = json.loads(lock_raw)
            require((lock["version"], lock["minecraft"], lock["neoforge"]) == (version, "1.21.1", "21.1.266"),
                    "Expected exact game and loader")
            require(PROVIDERS.items() <= IO["locked_jars"](lock).items(), "Selected provider differs")
            for member, expected in OVERLAYS.items():
                raw = s.read("overlay/" + member)
                require(digest(raw) == expected and c.read(client_root + "overlay/" + member) == raw,
                        "Existing paired generator recipe override differs")
                overrides[Path(member).name] = raw
            for member in s.namelist():
                if member.startswith("overlay/kubejs/server_scripts/") and member.endswith(".js"):
                    require(not member.endswith(DEST) and TARGET.encode() not in s.read(member),
                            "Another selected script already handles the exact recipe")
            exact_guard = s.read("overlay/mods/" + GUARD)
            require(digest(exact_guard) == PROVIDERS[GUARD], "Existing generator guard is not byte-identical")
            if not suffix:
                files[GUARD].write_bytes(exact_guard)
            profile_pins[version] = {"client_sha256": client_pin, "server_sha256": server_pin, "lock_sha256": lock_pin}
    return files, profile_pins, overrides


def native_bound(files):
    with ZipFile(files[MALUM]) as malum:
        raw = malum.read(MALUM_RECIPE)
        require(digest(raw) == MALUM_PIN, "Clay transmutation differs")
        require(json.loads(malum.read("data/malum/tags/block/unchained_rite_catalyst.json")) == {
            "values": ["malum:blighted_earth"]
        }, "Native catalyst differs")
    effect = invoke("javap", "-p", "-c", "-classpath", files[MALUM],
                    "com.sammy.malum.common.spiritrite.effect.arcane.UnchainedRiteEffect")
    effect = method(effect, "public void applyEffect(")
    require(all(marker in effect for marker in ("UNCHAINED_RITE_CATALYST:", "BlockPos.above:",
                "Item.getDefaultInstance:", "UnchainedTransmutationRecipe.output:", "setBlockStateWithExistingProperties:"))
            and all(marker not in effect for marker in ("shrink:", "extractEnergy:", "setItem:")),
            "Native rite must replace the target block with reusable catalyst and no added per-target debit")
    with ZipFile(files[IE]) as ie:
        data = json.loads(ie.read("data/immersiveengineering/recipe/crusher/prismarine.json"))
        require(data == {"type": "immersiveengineering:crusher", "energy": 3200,
                         "input": {"item": "minecraft:prismarine"},
                         "result": {"count": 4, "id": "minecraft:prismarine_shard"}},
                "Four-shard processing bill differs")

    code = invoke("javap", "-p", "-c", "-s", "-classpath", files[IRON],
                  "ironfurnaces.tileentity.furnaces.BlockIronFurnaceTileBase")
    start = method(code, "public static void tick(")
    require(start.index("getGeneratorBurn:") < start.index("ItemStack.shrink:", start.index("getGeneratorBurn:")),
            "Fresh native fuel cost ordering differs")
    # This is the exact tick site already owned by the selected conservation companion.
    require(start.index("2153: getfield") < start.index("2162: invokevirtual") < start.index("2235: invokevirtual")
            < start.index("2352: getfield") < start.index("2394: invokevirtual")
            and "generatorBurn:D" in start and "generatorRecentRecipeRF:I" in start,
            "Fresh fuel and post-debit countdown are no longer distinct")
    cache = invoke("javap", "-p", "-c", "-classpath", IO["SRG"], "net.minecraft.world.item.crafting.RecipeManager$1")
    require("lastRecipe:Lnet/minecraft/resources/ResourceLocation;" in cache
            and "Level;Lnet/minecraft/resources/ResourceLocation;)Ljava/util/Optional;" in cache,
            "Native cached recipe lookup no longer re-resolves by ID")
    kjs = invoke("javap", "-p", "-c", "-classpath", files[KUBE],
                 "dev.latvian.mods.kubejs.recipe.RecipesKubeEvent")
    require("UnknownRecipeSchema.SCHEMA:" in kjs and "IDFilter.id:" in kjs
            and "RECIPE_NOT_REMOVED:" in method(kjs, "public void applyChanges(")
            and "forEachRecipe:" in method(kjs, "public void remove("), "Native KubeJS exact removal path differs")
    return {"clay_recipe_sha256": MALUM_PIN, "native_crusher_FE": 3200,
            "shards_per_clay_block": 4, "selected_FE_per_shard": 27000,
            "fuel_augmented_gross_FE_per_clay_block": 216000,
            "fuel_augmented_FE_after_selected_crusher": 212800}


def verify(work, files, overrides):
    recipes = work / "recipes"
    recipes.mkdir()
    with ZipFile(files[IRON]) as z:
        raw = z.read(STOCK_FUELS + "prismarine.json")
        require(digest(raw) == STOCK_PIN, "Expected exact publisher fallback")
        stock = work / "publisher_prismarine.json"
        stock.write_bytes(raw)
        selected = {Path(n).name: z.read(n) for n in z.namelist()
                    if n.startswith(STOCK_FUELS) and n.endswith(".json")}
    selected.update(overrides)
    for name, payload in selected.items():
        (recipes / name).write_bytes(payload.decode("utf-8-sig").encode())
    classpath = os.pathsep.join((IO["classpath"](work), *[files[name].as_posix() for name in (IRON, KUBE, RHINO, GUARD)]))
    inputs = (SOURCE / "PrismarineFuelFixture.java", SOURCE / DEST, recipes, stock)
    args = work / "fixture.args"
    args.write_text(f'-Xmx256m\n--class-path "{classpath}"\n'
                    + "".join(f'"{p.as_posix()}"\n' for p in inputs), encoding="utf-8")
    result = invoke("java", "@" + str(args), cwd=work)
    require(RESULT in result, "Native verification marker missing")
    return {name: digest(payload) for name, payload in selected.items()}


def main():
    require(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Expected isolated build directory")
    OUT.mkdir(exist_ok=True)
    script = (SOURCE / DEST).read_bytes()
    with TemporaryDirectory(prefix="prismarine-hold-", dir=OUT) as folder:
        work = Path(folder)
        files, profiles, overrides = inputs(work)
        bound = native_bound(files)
        recipes = verify(work, files, overrides)
    proposal = {"components": {"iron-furnaces-prismarine-fuel-hold": {
        "requires": {"ironfurnaces": "4.3.2", "kubejs": "2101.7.2-build.381"},
        "depends_on": ["iron-furnaces-generator-conservation"],
        "overlays": [{"source": (SOURCE / DEST).relative_to(ROOT).as_posix(), "destination": DEST,
                      "sha256": digest(script)}]
    }}}
    encode = lambda value: (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    proposal_bytes = encode(proposal)
    receipt = {
        "schema": 1, "requirements": ["ENERGY-01", "REPL-02"], "side": "both", "recipe_removed": TARGET,
        "profile_pairs": profiles, "exact_providers_sha256": PROVIDERS, "selected_native_fuel_recipe_sha256": recipes,
        "publisher_target_recipe_sha256": STOCK_PIN, "untouched_paid_burn_guard_sha256": PROVIDERS[GUARD],
        "overlay_sha256": {DEST: digest(script)}, "recipe_budget": bound,
        "component_proposal_sha256": digest(proposal_bytes), "detached_native_fixture": RESULT, "minecraft_launched": False,
        "source_sha256": {p.relative_to(SOURCE).as_posix(): digest(p.read_bytes())
                          for p in SOURCE.rglob("*") if p.is_file()},
    }
    for relative, payload in (("overlay/" + DEST, script), ("component-proposal.json", proposal_bytes),
                              ("verification.json", encode(receipt))):
        target = OUT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        publish(target, payload)
        print(digest(payload), (OUT / relative).relative_to(ROOT).as_posix())
    print(RESULT)


if __name__ == "__main__":
    main()
