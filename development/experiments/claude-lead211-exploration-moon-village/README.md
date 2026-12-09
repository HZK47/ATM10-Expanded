# BOSS-03 Moon village Black Eye route (proposal for Integrated.213)

Requirement 14.3 (BOSS-03). Tests T-BOSS-02 (static only). Rebases onto the existing owner: End Progression owns the single global loot index, so this is a `component_replacements` proposal for `end-progression`, not a new component or a second index.

## Gap

Ad Astra's Moon dungeon (Cold Eye) and Mars temple (Old Eye) already carry eye routes. The surface Lunarian villages and Lunar Towers, the most accessible Moon structures after a Tier 1 rocket, carry none. The Black Eye otherwise comes only from buried treasure, shipwreck treasure and the heated press workshop in the Overworld.

## Change

Adds one NeoForge `add_table` modifier, `atm10expanded:dimensional_eye_routes/moon_village_black_eye`. It rolls the publisher's own End Remastered shipwreck pool (one roll, 5% `endrem:black_eye`) on `ad_astra:chests/village/moon/blacksmith` chests, only where the loot origin dimension is `ad_astra:moon`. Three templates place that table: `lunar_tower`, `lunarian_village/metalworks_1` and `metalworks_2`. The table's native items are untouched. The 5% rate matches the Overworld shipwreck rate and is deliberately low. The twelve-distinct-eye gate is unchanged.

The existing index `config/openloader/packs/atmx_end_exploration/data/neoforge/loot_modifiers/global_loot_modifiers.json` gains one entry (8 to 9). The replacement keeps every other End Progression overlay, JAR and publisher bytes.

| Item | sha256 |
| --- | --- |
| new modifier file | `a40de7ec136669e012aae05a0568b9d638095a282e6649525fbb8297255719de` |
| updated index | `b4589b891e08be91a3c8d58ddc7df48a4a0a7d7867e9c99739759338419895d9` |
| `previous_sha256` (all four 211 variants share it) | `75f58e160d76a69dbfc990a3785f0a4009209b80ebca81b85a41b194440b35ea` |

## Files

- `build.py` regenerates the overlay files in `testing/claude-lead211-exploration/overlay/` and the four proposals.
- `proposed-plan.json` (211 base), `proposed-plan-mobility-1.json`, `-skyfall-1.json`, `-stellar-1.json`: each includes the matching 211 plan and the `end-progression` replacement, with the preview.20 parent pins. Use exactly one.
- `verify.py` pins the four 211 archive pairs and checks providers, template placement, biome and dimension, the publisher pool, index growth, no second index, no path collision, no other modifier on the table, and proposal overlay hashes.
- `testing/claude-lead211-exploration/compose_check.py` composes each proposal with dependency and Mixin verification (scratch version `0.1.0-dev.scratch-precheck.3`, removed after).

## Unverified

Live modifier loading, Lootr per-player rolls on the Moon, actual structure generation, and multiplayer. The Lost Cities route stays blocked because that mod is not in the 211 lock.

## Rollback

Stop the profile, remove the added modifier file, and restore the previous index (8 entries). Eyes already found remain valid items. Unopened chests are the only ones affected.
