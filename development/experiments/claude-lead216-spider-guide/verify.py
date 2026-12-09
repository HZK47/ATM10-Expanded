"""Static check of the Field Manual entry for the paid Spider materializer route.

Checks the Patchouli shape and category, and that every command, cost and rule named in the text matches the
materializer 0.1.11 sources (the generated ProductionMaterialization and HnnOrdinarySpecies).
Usage: py -3.13 -B development/experiments/claude-lead216-spider-guide/verify.py
"""
import hashlib, json, re
from pathlib import Path
from runpy import run_path

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
ENTRY = SOURCE / "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/hnn_paid_spider_route.json"
MAT = ROOT / "development/experiments/claude-lead216-spider-chain/materializer"


def require(ok, note):
    if not ok:
        raise ValueError(note)


def main():
    raw = ENTRY.read_bytes()
    entry = json.loads(raw)
    require(entry["category"] == "atm10expanded:operations" and entry["icon"] == "hostilenetworks:sim_chamber"
            and entry["name"] and len(entry["pages"]) == 3
            and all(p["type"] == "patchouli:text" and p["title"] and p["text"] for p in entry["pages"]), "Bad entry shape")
    text = " ".join(p["text"] for p in entry["pages"])
    production = run_path(str(MAT / "build.py"))["spider_sources"]()["ProductionMaterialization.java"]
    species = (MAT / "HnnOrdinarySpecies.java").read_text(encoding="utf-8")
    require('manualCommands("spider", HnnOrdinarySpecies.SPIDER)' in production, "spider command node")
    sources = run_path(str(MAT / "build.py"))["spider_sources"]()
    require('Commands.literal("atmxmaterializer")' in sources["NativeMaterializerCommissioning.java"]
            and "ProductionMaterialization.commands()" in sources["NativeMaterializerCommissioning.java"]
            and 'manualCommands("production", HnnOrdinarySpecies.ZOMBIE)' in production, "root command path")
    for word in ("prepare", "debit", "reconcile", "release-industrial", "release-training", "release-industrial-discard"):
        require(f'"{word}"' in production and word in text, "Command missing or not registered: " + word)
    require("/atmxmaterializer production spider prepare" in text and "/atmxmaterializer production spider debit ATTEMPT" in text
            and "/atmxmaterializer production spider reconcile ATTEMPT" in text, "Exact command paths")
    custody = (ROOT / "development/experiments/hnn-materializer-native/ZombieCustody.java").read_text(encoding="utf-8")
    require("static final int ENERGY_FE = 128_000;" in custody and "128,000 FE" in text, "Energy cost stated")
    require("species.others()" in production and "Zombie, Skeleton and Spider" in text, "Three-route open-attempt rule")
    require("withoutUnpaidPassengers" in production and "Skeleton rider" in text, "Rider rule")
    require("SpiderOutcome.tierOf" in species and "Light Gray Dye" in text, "Outcome rules")
    require(not re.search(r"[–—]", text), "Avoid dash punctuation")
    print("PASS entry", hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
