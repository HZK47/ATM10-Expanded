# Three more dimension-scoped eye routes (proposal on Integrated.214)

BOSS-02 and BOSS-03. Same mechanism as `claude-lead211-exploration-moon-village`: NeoForge `add_table` modifiers that roll an existing End Remastered publisher pool on an existing native chest table, gated to the real loot-origin dimension. End Progression still owns the single global loot index, so this is one `component_replacements` of `end-progression` per variant, not a second index. The twelve-distinct-eye gate is unchanged.

| Route | Native tables | Dimension | Publisher pool | Rate |
| --- | --- | --- | --- | --- |
| `undergarden_depleted_mine_lost_eye` | `undergarden:chests/depleted_mine/normal`, `.../mound` | `undergarden:undergarden` | `endrem:minecraft/chests/abandoned_mineshaft` | 20% Lost Eye |
| `twilight_druid_hut_witch_pupil` | `twilightforest:chests/basement` (Druid Hut) | `twilightforest:twilight_forest` | `endrem:minecraft/entities/witch` | 10% Witch Pupil |
| `aether_dungeon_simple_dungeon_eyes` | `aether:chests/dungeon/bronze/bronze_dungeon`, `.../silver/silver_dungeon` | `aether:the_aether` | `endrem:minecraft/chests/simple_dungeon` | 2.5% Old Eye, 2.5% Lost Eye |

The Witch Pupil still needs the existing recipe with an Eye of Ender. The index grows 9 to 12 entries. Each modifier requires End Remastered and the structure's mod.

Hashes: `previous_sha256` of the Integrated.214 `end-progression` definition (identical in all four variants) is `aca3caaa7992173c4b346e0f976e982c919ad1f5b3c3704fd8ffd5e9f680fb31`. Overlay sha256: index `d0be9b01b6dcc43f7e8438d984f0c28b1c3cc1f1336234c50df92d07f831589b`, Undergarden `639aa832a9c9f7ce1519117eb41d262e42fbdcf67b5c1c91a50c0da275dfc357`, Twilight `8092d3382f295ae629e4cd6a6ebc5f494d408ab3942fbc480f4421deac174af1`, Aether `9b1dd485bb78b5900a79d24cb7c76f88e6007a5be86e28cc540bae04235f9729`.

Files: `build.py` (regenerates `testing/claude-lead216-exploration/overlay/` and the four proposals), `verify.py` (214 archive pins, pools, tables, dimensions, no collision, one index), `proposed-plan.json` (214 base) and `-mobility-1`, `-skyfall-1`, `-stellar-1`. Use exactly one. `testing/claude-lead216-exploration/compose_check.py` composes each with dependency and Mixin verification (scratch version `0.1.0-dev.scratch-precheck.4`).

Unverified: live loading and rolls; which exact Aether table ID each dungeon chest actually uses (the two top-level tables are in the mod's loot constants, but nested tables never trigger a modifier, so the real chest ID is unconfirmed and the Aether route may not fire); Lootr behavior; generation. Rollback: remove the three modifier files and restore the 9-entry index.
