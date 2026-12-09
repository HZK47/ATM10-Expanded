# Industrial concentrated and extended batches (0.1.10)

ALCH-01 and QUEST-04. The existing industrial brewing controller gets six more native batches. Each one is a second pass over a finished plain batch, using vanilla Glowstone or Redstone.

| Command | Base bottles | Reagent per group of up to 6 | Output |
| --- | --- | --- | --- |
| `/atmxbrew start strong_strength` | Potion of Strength | Glowstone Dust | Strength II |
| `/atmxbrew start long_strength` | Potion of Strength | Redstone Dust | Strength I, extended |
| `/atmxbrew start strong_healing` | Potion of Healing | Glowstone Dust | Instant Health II |
| `/atmxbrew start strong_swiftness` | Potion of Swiftness | Glowstone Dust | Swiftness II |
| `/atmxbrew start long_swiftness` | Potion of Swiftness | Redstone Dust | Swiftness I, extended |
| `/atmxbrew start long_night_vision` | Potion of Night Vision | Redstone Dust | Night Vision, extended |

Saved recipe IDs equal the vanilla potion IDs. Vanilla 1.21.1 has no Strong Night Vision and no Long Healing, so neither exists here.

## Why this shape

- It fills the ledger's open item, "Concentrated, longer-duration ... recipes", by adding level II only, which is the vanilla ceiling. The spec asks for "strong short-duration concentrations; long-duration moderate effects" and warns against raising every potion. No Resistance, Turtle Master or Regeneration batch is added, because those are multiplicative defense or sustained healing.
- The costs are finite and stack. A concentrate needs a finished paid batch as input, so it pays the full tier FE, cycle time and reagent twice: once for the base and once for the pass. Nothing is free or permanent. The bottles are ordinary vanilla potions.
- Nothing new is introduced. It uses the existing eight-field `RecipeChoice` constructor (charged reagent, native mix reagent, plain base potion, output), the same tier bottle counts (12, 24, 48, 96, 256), FE quote, barrel custody, blocked-outlet hold, recovery, claim ownership, Stellar power cube rule and `/atmxbrew status` and `cancel`. The live controller still rejects a batch unless `PotionBrewing.mix` produces the exact expected bottle.
- Native magic alchemy keeps its own role. Primal Magick's Concocter already has research-gated `strong_*` and `long_*` elixirs that cost Infernal mana, and Goety's Brewing Cauldron has soul-paid brews. This change covers only the FE-industrial path. It adds no magic recipe.

## Build

~~~powershell
py -3.13 -B development/experiments/claude-wave-magic/industrial-concentrates/build.py
py -3.13 -B development/experiments/claude-wave-magic/industrial-concentrates/negative_controls.py development/experiments/claude-wave-magic/industrial-concentrates/build.py
~~~

The build:
1. Binds all four Integrated.205 variants (base, stellar.1, mobility.1, skyfall.1). It checks archive hashes, the shared release lock, the provider pins (Advanced Brewing Stands 2.0.0, Mekanism, Field Draughts 0.1.0) and the server-only parent `atmx-industrial-brewing-transactions-0.1.9.jar` (`67fe8632924173dbb193998ca1be0d201cf0cc99952668850f403820dd70e2dd`).
2. Regenerates the 0.1.9 catalog source from the frozen predecessor chain. It requires every compiled `IndustrialBrewing*.class` to equal the shipped bytes.
3. Appends the six entries. It requires every controller class except `IndustrialBrewing$RecipeChoice.class` to remain byte-identical, then raises the mods.toml version to 0.1.10.
4. Runs `ConcentrateFixture` against the vanilla 1.21.1 registry and the packaged enum.

Output: `testing/claude-wave-magic/industrial-concentrates/atmx-industrial-brewing-transactions-0.1.10.jar` and `verification.json`.

## Verified (detached, 2026-12-09)

- Artifact SHA-256 `dd25fca8151aa279445bdfb707929168adb3beb3d0da4d0fe8ac18554d0b81e5`. A second run reproduced the same bytes.
- The fixture passed. It checks 16 exact saved IDs and commands. The first ten keep their 0.1.9 ordinals. Five absent IDs stay absent (`strong_night_vision`, `long_healing`, `turtle_master`, `strong_turtle_master`, `regeneration`). For each of the six new batches it checks the plain base, that the charged reagent equals the native mix reagent, that the reagent has no remainder, that a native mix exists and that the result is the exact expected drinkable bottle. `matchesOutput` rejects the base, the sibling variant, Awkward, splash and lingering bottles.
- Negative controls: a wrong output (`LONG_NIGHT_VISION` → plain Night Vision) failed with `controller rejects native result`. A charged reagent that differs from the native reagent failed with `native reagent is the charge`.

## Not verified

No live server was launched. Untested: registry load on NeoForge, command registration, a real station batch at each tier, FE debit, barrel custody and recovery across a restart, and Field Manual rendering.

## Interfaces and saved data

- New saved recipe IDs: `minecraft:strong_strength`, `minecraft:long_strength`, `minecraft:strong_healing`, `minecraft:strong_swiftness`, `minecraft:long_swiftness`, `minecraft:long_night_vision`. Jobs store the ID string (`tag.putString("recipe", recipe.id)`). Older orders decode unchanged.
- Config: the `enabledRecipes` default is every enum ID, so new worlds get all six. On an existing world, stop the server and append the six IDs to `serverconfig/atmx-industrial-brewing-server.toml`.
- Mixin targets: unchanged from 0.1.9. Only one class changed.
- Proposed shared guide: `kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/industrial_concentrates.json` under category `atm10expanded:operations`. The lead owns that shared path.

## Rollback

Finish or cancel any order that uses one of the six new IDs. Stop the server, swap back to 0.1.9 (`67fe8632…`) and remove the six IDs from `enabledRecipes`. 0.1.9's element validator (`RecipeChoice.byId(id) != null`) treats them as invalid, and NeoForge then corrects the list on load. Remove them yourself to keep the rest of the list as you set it. Finished bottles are ordinary vanilla potions and stay valid.
