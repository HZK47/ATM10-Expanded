"""Static check of the Field Manual entry for the aquatic and dimension HNN cohorts.

Checks the entry against the Patchouli shape of hnn_starlight_hunters, the registry category, and
the cohort sources (creature names, FE/t and outputs named in the text must match the data models).
Usage: py -3.13 -B development/experiments/claude-lead216-hnn-guide/verify.py
"""
import hashlib, json, re
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
ENTRY = SOURCE / "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/hnn_aquatic_and_dimension_routes.json"
COHORTS = [ROOT / "development/experiments/claude-lead216-bio06/cohort.json",
           ROOT / "development/experiments/claude-lead216-bio01-hnn/cohort.json"]
NAMES = {"minecraft:cod": "Cod", "minecraft:seagrass": "Seagrass", "minecraft:string": "String",
         "minecraft:phantom_membrane": "Phantom Membrane", "sushigocrafting:shrimp": "Shrimp",
         "sushigocrafting:raw_tuna": "Raw Tuna", "minecraft:feather": "Feather",
         "undergarden:depthrock_pebble": "Depthrock Pebble", "the_bumblezone:bee_stinger": "Bee Stinger",
         "minecraft:sugar": "Sugar"}


def require(ok, note):
    if not ok:
        raise ValueError(note)


def main():
    raw = ENTRY.read_bytes()
    entry = json.loads(raw)
    require(entry["category"] == "atm10expanded:operations" and entry["icon"] == "hostilenetworks:blank_data_model"
            and entry["name"] and len(entry["pages"]) == 2
            and all(p["type"] == "patchouli:text" and p["title"] and p["text"] for p in entry["pages"]), "Bad entry shape")
    text = " ".join(p["text"] for p in entry["pages"])
    rows = [r for path in COHORTS for r in json.loads(path.read_bytes())]
    require(len(rows) == 9, "Expected nine cohort rows")
    outputs = {o for r in rows for o in r["outputs"]}
    require(outputs == set(NAMES), "Output names table is out of date")
    require(all(NAMES[o] in text for o in outputs), "An output is missing from the entry")
    for fe in (64, 128):
        listed = sorted({r["entity"] for r in rows if r["simulation_fe_per_tick"] == fe})
        require(listed and f"{fe} FE/t" in text, f"{fe} FE/t not stated")
    big = {r["entity"] for r in rows if r["simulation_fe_per_tick"] == 128}
    require(big == {"biomeswevegone:man_o_war", "the_bumblezone:beehemoth"}, "128 FE/t creature set changed")
    require(all(r["simulation_fe_per_tick"] in (64, 128) for r in rows), "Unexpected FE/t value")
    for word in ("Dolphins", "Sea Turtles", "Man O' Wars", "Shrimp", "Tuna", "Tiny Birds", "Stoneborn", "Beehemoths", "Honey Slimes"):
        require(word in text, "Creature missing: " + word)
    require(not re.search(r"[–—]", text), "Avoid dash punctuation")
    print("PASS entry", hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
