"""Selected Integrated.208 recovery bounds for the two added Furnace items."""
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile

AQUATIC = "create_aquatic_ambitions-1.21.1-2.0.4.jar"
SPONGE = "minecraft:sponge"
WET = "minecraft:wet_sponge"
CRACKED = "minecraft:cracked_nether_bricks"
NETHER = "minecraft:nether_bricks"
PINS = {
    AQUATIC: "d50180fd30dc7f034ea4ad5185d18cfa652457be1d8e7a45f0b491d0e6642d44",
    "Mekanism-1.21.1-10.7.19.85.jar": "004dbc9f3106f4d192aeaa1ee1190dd16ec9ca8059ed3d093b80034f4c574f43",
    "goety-3.2.3.jar": "aac7ab93f540d0c2994e90abdda9da71c652d110adae527bccfb7ea61142cb79",
    "FarmersDelight-1.21.1-1.3.4.jar": "139ad7696462c89c03eea463f805abffa552526c5dadaadae221dd9624cb197c",
    "enderio-8.2.13-beta.jar": "cb1317ed5e1178858b86988c9ac414ad390d58f5b5f05358c5174edeb3d67d12",
    "allthecompressed-1.21.1-4.4.0.jar": "d1b0c1135d8c206b8f18c73afa08256c74f8b9504626f90e2a64614c92163c36",
    "malum-1.21.1-1.8.2.jar": "38f4fa53e8da9e3d67aa5f54f98fd7c83cb342f0463ce5c63a6864229c88efa8",
    "railcraft-reborn-1.21.1-1.2.17.jar": "84259653468625c06ef46e0ef837afc87a0af4cd96fd9b10f8cd8da5b4830d9e",
}
GENERATOR = "kubejs/data/ironfurnaces/recipe/generator_blasting/prismarine.json"
GENERATOR_SHA = "c4ef0522c34d47025567ab2d180c8d63e55d2a2b3e27a8050096f2a125fb6249"


def proof(profile, sources, installed, prices, vanilla, require):
    """Assert selected leaf recipes/counts and account for the cyclic maximum before setting prices."""
    members = {}

    def read(jar, member):
        require(installed[jar] == PINS[jar], "Recovery provider pin differs: " + jar)
        source = sources[jar]
        raw_jar = source if isinstance(source, bytes) else source.read_bytes()
        require(sha256(raw_jar).hexdigest() == PINS[jar], "Recovery provider bytes differ: " + jar)
        require(not any(p.endswith("/" + member) for p in profile.server.namelist()),
                "Recovery recipe/resource is overridden: " + member)
        with ZipFile(BytesIO(raw_jar)) as nested:
            raw = nested.read(member)
        members[member] = sha256(raw).hexdigest()
        return json.loads(raw.decode("utf-8-sig"))

    sponge = read(AQUATIC, "data/create_aquatic_ambitions/recipe/channeling/wet_sponge_revival.json")
    require(sponge == {"type": "create_aquatic_ambitions:channeling", "ingredients": [{"item": SPONGE}],
                       "results": [{"id": WET}, {"id": WET, "chance": 0.25}]}, "Sponge yield changed")
    for path, mode, ingredient, result in (("tank_empty/sponge", "empty", WET, SPONGE),
                                              ("tank_fill/wet_sponge", "fill", SPONGE, WET)):
        enderio = read("enderio-8.2.13-beta.jar", "data/enderio/recipe/" + path + ".json")
        require(enderio == {"type": "enderio:tank", "fluid": {"amount": 1000, "fluid": "minecraft:water"},
                            "input": {"item": ingredient}, "mode": mode, "output": {"count": 1, "id": result}},
                "Sponge tank exchange changed")
    compressed = read("allthecompressed-1.21.1-4.4.0.jar", "data/allthecompressed/recipe/compress/sponge_1x.json")
    decompressed = read("allthecompressed-1.21.1-4.4.0.jar", "data/allthecompressed/recipe/decompress/sponge_1x.json")
    require(compressed["pattern"] == ["###"] * 3 and compressed["key"] == {"#": {"item": SPONGE}}
            and compressed["result"] == {"count": 1, "id": "allthecompressed:sponge_1x"}
            and decompressed["ingredients"] == [{"item": "allthecompressed:sponge_1x"}]
            and decompressed["result"] == {"count": 9, "id": SPONGE}, "Sponge storage round trip changed")

    mekanism = read("Mekanism-1.21.1-10.7.19.85.jar",
                    "data/mekanism/recipe/enriching/conversion/cracked_nether_bricks_to_nether_bricks.json")
    require(mekanism["input"] == {"item": CRACKED, "count": 1}
            and mekanism["output"] == {"id": NETHER, "count": 1}, "Nether Brick enrichment counts changed")
    goety = read("goety-3.2.3.jar", "data/goety/recipe/pulverize/nether_brick_pulverize.json")
    cutting = read("FarmersDelight-1.21.1-1.3.4.jar", "data/farmersdelight/recipe/salvaging/nether_bricks.json")
    require(goety["ingredient"] == [{"item": CRACKED}] and goety["item_result"] == {"count": 4, "id": "minecraft:nether_brick"}
            and cutting["ingredients"] == [{"item": NETHER}]
            and cutting["result"] == [{"item": {"count": 4, "id": "minecraft:nether_brick"}}],
            "Nether Brick salvage count differs")
    with ZipFile(vanilla) as z:
        raw = z.read("data/minecraft/recipe/nether_bricks.json")
    vanilla_recipe = json.loads(raw)
    require(vanilla_recipe["pattern"] == ["##", "##"] and vanilla_recipe["key"] == {"#": {"item": "minecraft:nether_brick"}}
            and vanilla_recipe["result"] == {"count": 1, "id": NETHER}, "Nether Brick vanilla composition changed")
    members["data/minecraft/recipe/nether_bricks.json"] = sha256(raw).hexdigest()
    require("minecraft:nether_brick" not in prices, "Loose Nether Brick now has an independent paid comparison")

    clay = read("malum-1.21.1-1.8.2.jar", "data/malum/recipe/spirit_transmutation/prismarine_from_clay.json")
    shards = read("railcraft-reborn-1.21.1-1.2.17.jar", "data/railcraft/recipe/crusher/crushing_prismarine.json")
    require(clay["input"] == {"item": "minecraft:clay"} and clay["result"] == {"count": 1, "id": "minecraft:prismarine"}
            and shards["ingredient"] == {"item": "minecraft:prismarine"}
            and shards["outputs"] == [{"count": 4, "probability": 1.0, "result": {"item": "minecraft:prismarine_shard"}}],
            "Independent Clay conversion changed")
    generator = profile.server.read("overlay/" + GENERATOR)
    require(sha256(generator).hexdigest() == GENERATOR_SHA and json.loads(generator)["energy"] == 27000,
            "Selected Prismarine generator fuel floor changed")
    members[GENERATOR] = GENERATOR_SHA

    def earth(item):
        bill = prices[item]["matter"]
        require(set(bill) == {"replication:earth"}, "Expected a single Earth substrate: " + item)
        return bill["replication:earth"]

    return {
        "wet_sponge_earth": earth(WET),
        "nether_bricks_earth": earth(NETHER),
        "sponge_recovery_expected_earth": 1.25 * earth(WET),
        "sponge_recovery_max_earth": 2 * earth(WET),
        "nether_bricks_recovery_max_earth": earth(NETHER),
        "native_wet_sponge_bucket_water_mB": 1000,
        "clay_prismarine_route_gross_FE_per_block": 4 * 27000 * 2,
        "route_members_sha256": members,
    }
