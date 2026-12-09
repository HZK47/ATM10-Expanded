import sys
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
build_path = sys.argv[1]
cases = {
  "wrong output": ("Potions.LONG_NIGHT_VISION);", "Potions.NIGHT_VISION);"),
  "wrong reagent": ('LONG_STRENGTH("minecraft:long_strength", "Extended Strength", Items.REDSTONE, "Redstone Dust",\n            Items.REDSTONE,',
                    'LONG_STRENGTH("minecraft:long_strength", "Extended Strength", Items.GLOWSTONE_DUST, "Redstone Dust",\n            Items.GLOWSTONE_DUST,'),
}
for label, (old, new) in cases.items():
    module = run_path(build_path)
    recipes = module["CONCENTRATE_RECIPES"]
    assert recipes.count(old) == 1, label
    g = module["build"].__globals__
    g["CONCENTRATE_RECIPES"] = recipes.replace(old, new)
    parent, profiles, baseline, deps = module["select_parent"]()
    out = module["OUT"]
    with TemporaryDirectory(prefix="neg-", dir=out) as folder:
        try:
            module["build"](Path(folder), parent, baseline, deps)
            print("NEGATIVE CONTROL DID NOT FAIL:", label)
        except BaseException as error:
            print("rejected as expected:", label, "->", [l for l in str(error).splitlines() if "AssertionError" in l][:1])
