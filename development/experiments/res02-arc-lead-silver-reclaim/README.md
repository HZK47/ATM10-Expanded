# Arc Furnace Lead and Silver plate recovery

Feed the existing Immersive Engineering Arc Furnace one ordinary Lead or Silver Plate and no additives. It returns one normal same-grade AllTheOres ingot at the original nominal 51,200 FE over 100 recipe ticks. The two original IDs and Immersive Engineering condition stay intact. The empty additive list replaces each original list containing an impossible empty ingredient.

The existing Create and Metal Press paths spend one ingot per plate. Railcraft spends four ingots for four plates. Productive Metalworks and Embers use 90 mB per ordinary plate or ingot. NuclearCraft, TFMG and Modern Industrialization retain their one-ingot-per-plate bills, including two plates for a two-ingot part. The Modern Industrialization Macerator still returns one matching dust per plate. The source archive includes two raw Metal Press recipes at different costs. The inherited Almost Unified energy rule favors a higher cost when it deduplicates them, so neither raw forward value is used as a live machine rate claim. The pack's separate generic Arc recycling hold stays in place.

Run from the workspace root.

```powershell
python -B development/experiments/res02-arc-lead-silver-reclaim/build.py
```

The generated overlay and full verification receipt (`verification-full.json`) sit in `testing/res02-arc-lead-silver-reclaim-build`. Select the two shared `kubejs/data/alltheores/recipe/arcfurnace/{lead,silver}/from_plate.json` resources together. No extra JAR or save format is introduced. Removing the two overlays before a stopped-profile reload restores the original recipes. The pinned detached codec uses the selected tag membership and tests the original rejection, accepted grades, same-grade output and nominal costs. Live machine matching and throughput remain unverified.
