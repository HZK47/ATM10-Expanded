# Industrial concentrate and extension integration

ALCH-01 and QUEST-04. This handoff selects the six native vanilla second-pass mixes built by `claude-wave-magic/industrial-concentrates`. The exact controller change is the appended recipe catalog and its mod version. It keeps the first ten saved recipe IDs, payment, recovery, claim checks, and the native potion matching rules.

The station accepts the corresponding exact plain drinkable potion from any supported brewing route. Processing a second pass pays its own energy, time and reagent. Making both passes in the industrial station pays each pass. Use Glowstone for Strength II, Instant Health II, and Swiftness II. Use Redstone for extended Strength, Swiftness, and Night Vision.

Use `python -B development/experiments/industrial-brewing-integrated209/build.py` after building the original handoff. It verifies the authored receipt and native JAR delta, matches all four exact Integrated.209 packages, and emits an unselected composition proposal under `testing/industrial-brewing-integrated209-build/`.

An existing world's effective `atmx-industrial-brewing-server.toml` can retain an explicit older `enabledRecipes` list. Stop the server, back up its world and config, and append the six IDs to the existing world `serverconfig` file if present, or root `config` file otherwise. Preserve all existing entries and the matching 0.1.9 backup. Finish or cancel orders on the six added IDs before returning to 0.1.9. Finished bottles remain ordinary vanilla items. Live recipe, menu, custody, and save acceptance remain open.
