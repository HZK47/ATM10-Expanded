# MI blast furnace steel batch feed (Super Factory Manager example)

ENERGY-02 / PROG-01 (optional native automation). Lane notebook: `reference/coordination/claude-wave-205/lead216-energy02-sfm.md`. Component key: `claude-lead216-energy02-sfm`. Sibling example: `stellar-condensate-resumption` (fluid, Oritech).

## What it adds

One optional Super Factory Manager program, `blueprints/sfm/mi_blast_furnace_steel_feed.sfml`, shipped the same way as `blueprints/sfm/stellar_coolant_return_resume.sfml`. It feeds a Modern Industrialization Electric Blast Furnace through its own item input hatch and drains the finished steel. No recipe, config, Mixin or code changes. The cycle stays paid by the native recipe `modern_industrialization:materials/blast_furnace/steel_with_carbon` (1 carbon dust plus 4 iron dust becomes 5 steel ingots, 16 EU/t for 400 ticks); the program creates no item and no energy.

Labels (assign each to exactly one real endpoint, all read from the TOP face; adjust the sides for your build): `supply_chest` (private input chest or barrel), `blast_input` (the furnace's item input hatch), `blast_output` (its item output hatch), `steel_vault` (a chest for steel). Each redstone pulse:
1. moves any steel ingots from the output hatch to the vault (other items stay);
2. only when the input hatch holds no carbon dust and no iron dust, and the chest holds at least 1 carbon dust and 4 iron dust (tag `c:dusts/iron`), moves exactly 1 plus 4 into the hatch (`OUTPUT RETAIN`).

One batch is staged at a time, so a stalled or unpowered furnace never accumulates inputs, and a short supply stages nothing instead of a partial recipe. The supply chest should hold only dusts you mean to burn; an iron dust from any mod tagged `c:dusts/iron` qualifies, and the furnace's own recipe decides whether it works. Use a manager that is the only writer to the hatch. Pulse it with a clock or a comparator from the output.

SFM syntax note: the pinned 4.34.0 grammar has no standalone `#tag`; tags use `*:* WITH TAG c:dusts/iron`. That was checked with the pinned lexer and parser.

## Reproduce

`py -3.13 -B development/experiments/claude-lead216-energy02-sfm/verify.py` (about four minutes; each fixture run compiles with javac). It pins SFM 4.34.0, the NeoForge and Minecraft jars used by the existing SFM fixture, and the MI 2.5.12 jar and recipe. It checks the four Integrated.214 pairs (checksums, base pair against the receipt, no overlay or name collision, no pack override of the MI steel blast recipe). It then parses the real program in the pinned SFM parser and runs one pulse with the normal `ExecuteProgramBehaviour` against detached item handlers, with seven scenarios, plus five mutants that the fixture must reject (no empty-hatch guard, no supply gate, oversized batch, wrong drain target, drain everything). `OUTPUT RETAIN` is defense in depth: the empty-hatch guard already prevents an overfill, so removing it is not detectable by the fixture.

## Unverified

No Minecraft launch. The fixture maps vanilla stand-in items onto the Modern Industrialization ids and the iron dust tag at the registry lookup only, because the MI mod is not loaded in the detached bootstrap, so the real MI registry names, tag membership at runtime, the actual EBF hatch faces and capabilities, cable discovery, label assignment, and cold-restart behavior remain runtime acceptance. The EBF is a multiblock, and its item hatch exposing the input and output slots to SFM is assumed from standard hatch behavior.

## Rollback

Drop the component. Remove or disable a saved Factory Manager disk separately to stop a program that was already loaded.
