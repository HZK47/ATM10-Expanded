# Knightmetal Axe Refit

COMBAT-01 and PROG-01. This adds a paid Smithing Table upgrade from an existing Ironwood Axe to the native Knightmetal Axe. The Ironwood refit line already covers Twilight Forest swords (`knightmetal-sword-refit`) and armor (`knightmetal-armor-refit`). This component adds the axe, the mid-tier heavy-impact weapon.

## Recipe

At a vanilla Smithing Table, place:

- one Armor Shard Cluster in the template slot,
- the Ironwood Axe in the base slot,
- one Knightmetal Loop (`twilightforest:knightmetal_ring`) in the addition slot.

Taking the output consumes all three inputs and returns one `twilightforest:knightmetal_axe`. The recipe ID is `atmx_knightmetal_axe:refit_ironwood_axe`. It is a native `minecraft:smithing_transform` loaded through a dedicated OpenLoader pack and gated on `neoforge:mod_loaded` `twilightforest`.

## Cost and progression

Helmet Crabs and Goblin Knights drop Armor Shards. Nine shards make a cluster. Smelting or blasting a cluster gives one Knightmetal Ingot. The native Knightmetal Loop takes four ingots in a ring.

| Route | Knightmetal ingot-equivalents | Other input |
| --- | ---: | --- |
| Fresh native Knightmetal Axe | 3 | 2 wooden rods |
| This refit | 5 (1 cluster + 4-ingot Loop) | the Ironwood Axe itself (3 Ironwood Ingots) |

The refit costs two more Knightmetal ingot-equivalents than a fresh axe and also consumes the donor. That premium is the price for keeping the donor's existing work. It follows the armor refit's paid-retention rule. The sword refit is cheaper because the stock sword costs only two ingots. The fresh craft, the Ironwood recipe and the Loop's other native uses (Block and Chain) are unchanged.

## Native stats (Twilight Forest 4.8.3345, read from bytecode)

| | Ironwood Axe | Knightmetal Axe |
| --- | --- | --- |
| Damage per fully charged hit, no bonuses | 9 HP | 10 HP |
| Attacks per second | 0.9 | 1.0 |
| Durability | 512 | 512 |
| Enchantment value | 25 | 8 |
| Native effect | Crafted with Fortune I | +2 damage against targets with zero armor (`ToolEvents`, uses `getOriginalDamage() + 2`) |

Both items are in `minecraft:axes`, so axe shield-disable, Apotheosis weapon-category affixes and gem categories do not change. Durability is equal, so absolute wear carries over exactly. The Knightmetal Axe complements the Knightmetal Sword, which adds damage against armored targets. The axe applies pressure to unarmored targets.

The vanilla `SmithingTransformRecipe` copies the donor's component patch to the result. That patch includes wear, custom name, enchantments (including the crafted Fortune I), repair cost, and Apotheosis sockets, gems and affixes. The refit adds no sockets and no gem generation. It changes no tier membership, attributes or combat rules.

## Exact inputs

- Integrated.211 pairs in `testing/packaged-candidates/`, verified by SHA-256 (client / server):
  - `0.1.0-dev.integrated.211`: `34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba` / `5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb`
  - `0.1.0-dev.integrated.211-mobility.1`: `1b1df54f62ae64b5c91498f5b56425e86571659064f0e23b17ae03f8ff07893d` / `563d47d1090eaeec53d055ac30c44a17b1c6edfe91d0a6a8f58966ce0e7a7138`
  - `0.1.0-dev.integrated.211-skyfall.1`: `75b14e2e2cbeed0e5d0ae6907d6ebb8106dc429432bbabb899f08f102170d44b` / `0973a82c644aa8b83f95e54c8710e935b71c31cced1c412bb01914e416f5e7b5`
  - `0.1.0-dev.integrated.211-stellar.1`: `d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab` / `c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43`
- Parent `0.1.0-preview.20`: client `b3fd5f40…588d`, server `d3e663f5…887f` (checked against every Integrated.211 lock).
- Upstream `downloads/ServerFiles-8.6.zip` `394e4b38…c894` (equal to each lock's `upstream.server_sha256`).
- `mods/twilightforest-1.21.1-4.8.3345-universal.jar` `493da16d…aba35`, `OpenLoader-neoforge-1.21.1-21.1.5.jar` `c0becabb…42ff`, `Patchouli-1.21.1-93-NEOFORGE.jar` `959af52e…f993` (baseline pins in each lock).
- Native recipe, tag, lang and class witnesses are listed in `NATIVE` in `build.py`.

Overlay files (SHA-256):

- `config/openloader/packs/atmx_knightmetal_axe_refit/pack.mcmeta`: `eeca7d33f640d847cfac74900c557b5191f45df44575848b6e42295b7fc4011a`
- `config/openloader/packs/atmx_knightmetal_axe_refit/data/atmx_knightmetal_axe/recipe/refit_ironwood_axe.json`: `cc22758eee43289afffc9ddf875611928116d65ad4d4ca432849c3903beb0a73`
- `kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/knightmetal_axe_refit.json`: `237c5663b38a08c8b9ab6696897136e6eb8c888bb5f315497da983a366124cdc` (optional, in the existing `atm10expanded:operations` category)

The plan is `proposed-plan.json`. Its dependency is `field-manual` through `depends_on`. Its `requires` lists only parent-provided mods: `twilightforest` 4.8.3345 and `openloader` 21.1.5.

## Build and verify

```
py -3.13 -B development/experiments/claude-lead211-weapons-knightmetal-axe-refit/build.py
```

The script reads all inputs read-only and fails on any mismatch. It writes `testing/claude-lead211-weapons/atmx-knightmetal-axe-refit-0.1.0.zip` (deterministic, SHA-256 `d88f0e2ce70fa68e2fbb99d87bf5ee4a5180c27afa8d5dd39c93b31905e2975f`) and `testing/claude-lead211-weapons/verify-evidence.json`.

## Verified (static and detached, 2026-12-09)

- All four Integrated.211 client and server archives match their pinned hashes and `SHA256SUMS.txt`. The client and server locks are identical, and each lock names the preview.20 parent and the `field-manual` component.
- No destination of this component appears in any lock's `overlay_sha256` or `server_overlay_sha256`, or in any archive. The recipe ID and the `atmx_knightmetal_axe` namespace occur in no overlay recipe path, KubeJS script or Twilight Forest data. No existing overlay or upstream KubeJS script mentions the Ironwood Axe, the Knightmetal Axe or the Knightmetal Loop. No other smithing recipe uses the Ironwood Axe as its base.
- The recipe has the same JSON shape as the integrated `atmx_knightmetal:refit_ironwood_sword` recipe, with only the base, addition and result IDs changed. That sword recipe was decoded by the native codec in its own detached fixture.
- The native costs are confirmed: fresh axe 3 ingots, Loop 4 ingots, cluster 9 shards, one ingot per smelted or blasted cluster, Ironwood Axe with Fortune I. The tag, English names and the unarmored-bonus hook are also confirmed. `javap` confirms the tier and attribute constants behind the stats table.
- Mutation check: changing the addition to a Knightmetal Ingot makes the build fail.

## Unverified

- Native codec decoding of this exact file and the in-game recipe load. No Minecraft launch was allowed (testing hold), and no Java fixture was written for this component.
- Live Smithing Table UI, JEI display, multiplayer smithing, and component carryover on real stacks, including Apotheosis sockets and affixes.
- Live combat values and the unarmored bonus in play. Integration into a numbered candidate through `build_candidate.py`.

## Rollback

Remove the three overlays (or drop the component from the plan). New refits stop. Axes already refit stay ordinary native `twilightforest:knightmetal_axe` stacks with their carried components. The component has no save data, Java, config changes or upstream edits.
