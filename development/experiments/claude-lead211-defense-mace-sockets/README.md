# Allthemodium mace socket tiers

Requirements: **GEAR-01** (13.1 socket progression), with **COMBAT-02** (12.2 mace identity) as the affected weapon family. Tests: T-GEAR-01, T-SAVE-01. Status: implemented and statically verified against Integrated.211. Not selected in any plan and not run.

## Gap

Apotheosis Socket Progression keeps the socket caps in one sigil recipe (`kubejs/data/apotheosis/recipe/sigil_add_sockets.json`, D-076). Tier membership comes from exact item tags. In Integrated.211 the Allthemodium, Vibranium and Unobtainium weapon tags hold only the three swords, plus the Draconic swords added by a separate pack. AllTheModium 3.2.1 also ships three maces, crafted in a smithing chain: vanilla mace, then Allthemodium, Vibranium and Unobtainium mace. ATM10 quests ask for all three. They fell back to the conventional limit of two sockets, so a player who chose the mace over the sword lost the whole socket progression.

## Change

One KubeJS server script, `kubejs/server_scripts/atm10expanded/atm_mace_socket_eligibility.js`, adds each mace to the weapon tag of its own tier. It uses the same pattern as the existing MekaSuit eligibility script:

| Item | Tag | Socket cap through the ordinary Sigil of Socketing |
| --- | --- | --- |
| `allthemodium:allthemodium_mace` | `atmxsocketprogression:allthemodium_weapons` | 2 → 4 |
| `allthemodium:vibranium_mace` | `atmxsocketprogression:vibranium_weapons` | 2 → 6 |
| `allthemodium:unobtainium_mace` | `atmxsocketprogression:unobtainium_weapons` | 2 → 8 |

The vanilla `minecraft:mace` keeps two sockets. No recipe, cap, gem, rarity, Mixin, JAR, registry or saved-data change is made. The caps still come only from the existing sigil recipe. A script is used instead of an OpenLoader tag file because the two Draconic sword packs already hold the single permitted additive co-owner slot for `vibranium_weapons` and `unobtainium_weapons` in `build_candidate.compose`.

Why this is native and bounded:
- `ATMMace` extends `MaceItem`, adds no item abilities, and sets main-hand attack damage to its tier bonus (positive for all three tiers). Apotheosis 8.9.0 therefore resolves it to `melee_weapon` (`SWORD_DIG`, or default main-hand damage above 1.0). The bow, breaker, shield, trident and shears predicates cannot match it. No loot-category data-map override (Apotheosis, ATM10 or any Integrated.211 file) names a mace.
- Each upgrade is a vanilla `smithing_transform`. The running class, patched by NeoForge 21.1.266, uses `transmuteCopy`, which keeps the stored socket count and gems. Every tier's cap is at least the cap of its base, so an upgrade never yields an above-cap stack. Gems stay recoverable with the native Sigil of Withdrawal. The upgrade consumes the base, so nothing is duplicated.
- Melee gems carry no `dodge_chance`. The passive avoidance bound in `claude-wave-205/defense.md` does not change.

## Inputs (SHA-256)

| Input | SHA-256 |
| --- | --- |
| Integrated.211 client / server | `34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba` / `5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb` |
| Integrated.211-mobility.1 client / server | `1b1df54f62ae64b5c91498f5b56425e86571659064f0e23b17ae03f8ff07893d` / `563d47d1090eaeec53d055ac30c44a17b1c6edfe91d0a6a8f58966ce0e7a7138` |
| Integrated.211-skyfall.1 client / server | `75b14e2e2cbeed0e5d0ae6907d6ebb8106dc429432bbabb899f08f102170d44b` / `0973a82c644aa8b83f95e54c8710e935b71c31cced1c412bb01914e416f5e7b5` |
| Integrated.211-stellar.1 client / server | `d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab` / `c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43` |
| allthemodium-3.2.1_mc_1.21.1.jar (locked in all four) | `c18a46415b3740b5c7625656c3e8f67d4b2019022fe113f7f5a2768a3e63df0a` |
| Apotheosis-1.21.1-8.9.0.jar (locked) | `23a8b4a21d0d8744f097c77c8a96fcba14c4b95f3b1bb542412f40dab272872e` |
| kubejs-neoforge-2101.7.2-build.381.jar (locked) | `e4539156a6e93badf140d050306d2b4d7975037541b3c51f746cf78bf6fe14a2` |
| atmx-apotheosis-socket-progression-0.1.0.jar (locked) | `cab23bbefe9b053c511038d456e3202bcc83603a934f7544bd0f4d2f61ce404c` |
| Packaged `sigil_add_sockets.json` (both sides, all four) | `55661acb9cdb1936ef4eae79d1e97feae4cdf23e37f15a40f353eed2e52e69ae` |
| ATM10 8.6 `loot_category_overrides.json` | `1dd2e3ba360318561a2b11311f60d2738f301f79a47fcdcf28a349c52093a42c` |
| NeoForm `server-1.21.1-20240808.144430-srg.jar` | `26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71` |
| `neoforge-21.1.266-server.jar` (patched classes) | `1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331` |

## Verify

    py -3.13 -B development/experiments/claude-lead211-defense-mace-sockets/verify.py

The script needs the Temurin 21 `javap` and takes about 1.5 minutes. For each of the four Integrated.211 package pairs it checks:
- The archive hashes, matching client and server locks, the locked JARs and the sigil recipe bytes.
- That the new overlay destination is free on both sides. No package text file or nested JAR resource names a mace, except the Skyfall `enchantable/mace` tag. The only other script writing socket tags is the known MekaSuit script. No package ships a loot-category override.
- A detached tier fixture that mirrors `TieredSocketRecipe.socketLimit`: each mace goes from 2 to exactly 4, 6 and 8, the vanilla mace stays at 2, every existing tag member keeps its cap, and no upgrade base exceeds its result's cap.
- An in-memory `build_candidate.compose` of the real plan plus this component. Every packaged overlay stays byte-identical, the only addition is the script on both sides, and no JAR changes.

It also runs the bytecode checks listed above. The receipt is written to `testing/claude-lead211-defense/mace-sockets-verification.json`.

## Select

Merge `proposed-plan.json` component `atm-mace-socket-tiers` into a later integrated plan. It depends on `apotheosis-socket-progression`. All required mods (`apotheosis` 8.9.0, `allthemodium` 3.2.1, `kubejs` 2101.7.2-build.381) are ATM10 parent mods.

## Not verified

- Runtime: the KubeJS tag reload adding the three maces, client tag sync, the tooltip showing 4, 6 or 8, JEI display, and Smithing Table menu behavior with the higher counts.
- The smithing upgrade carrying an invested mace between tiers in game.
- Balance: mace smash damage scales with fall distance, so eight gems on an Unobtainium mace may give larger burst than eight on the sword. This needs COMBAT-04 measurement (dive versus sword DPS, PvP).
- Field Manual text for the mace tiers. No guide entry is added.
- Out of scope, recorded for the lead: ATM axes (melee by attack damage, but tools need their own policy per 13.1), the Alloy Paxel (breaker), and the registered `allthemodium_bow`, `unobtainium_crossbow`, `vibranium_shield` and `alloy_trident`. ATM10 8.6 gives those four no recipe and removes them from their enchantable and `c:tools` tags, so they were not enrolled.

## Rollback

Remove the component (one script) from matched client and server profiles while they are stopped. New sigil additions on maces then stop at two. Maces that already hold more sockets keep their stored native sockets and gems, which stay readable and withdrawable. To reverse sockets already added, restore the pre-test snapshot. There is no saved state.
