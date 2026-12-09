# Arc Furnace plate recovery: Tin, Zinc, Platinum, Osmium, Uranium

RES-02 (T-RES-02). Static only; no launch. Baseline Integrated.215 (Client a62504cb...a750, Server 0b5a7dc9...ccb6), parent Preview.20. Component key `claude-lead216-res02`, `requires` alltheores 3.2.0 and immersiveengineering 12.4.2-194, no side, no depends_on.

## Finding
AllTheOres 3.2.0 ships 24 `arcfurnace/<metal>/from_plate` recipes. 19 declare `"additives": [[]]` (one empty ingredient) which IE's matcher can never satisfy. Integrated.215 already repairs Aluminum, Bronze, Lead, Silver and Nickel (copper, iron, gold, netherite are valid upstream). Still dead: tin, zinc, platinum, osmium, uranium (this component) and brass, constantan, electrum, enderium, invar, iridium, lumium, signalum, steel (alloys and special grades, left out: their plate and gear economies have separate suppliers and open accounting, see `res02-ordinary-gear-reclaim`).

## Change
Five same-ID overrides `kubejs/data/alltheores/recipe/arcfurnace/{tin,zinc,platinum,osmium,uranium}/from_plate.json`, identical to the upstream files except `additives` is `[]`. Each keeps the IE condition, input `c:plates/<metal>`, output one `alltheores:<metal>_ingot`, 51,200 FE, 100 ticks (same shape as the installed Lead and Silver files). SHA-256 (new / upstream): tin 9e36c82a.../0b41bd0e..., zinc 5a1b4c88.../a162ff2b..., platinum 6975c021.../4c708e56..., osmium 4df294bd.../5f0bb75c..., uranium 72b01deb.../994ff0e7... (full values in verify.py and the plan). No upstream_sha256 key (data files under kubejs, as the Lead/Silver plan).

## Yield proof (no positive loop)
verify.py enumerates every recipe in the pinned jars (AllTheOres, IE, MI, Productive Metalworks, Railcraft, Embers, NuclearCraft, Create, Create Addition, Mekanism More Machines) that outputs a plate of these metals or `c:plates/<metal>`, computes ingot-equivalents per plate, and fails on any unrecognized producer or any cost below 1. Result: 16 tin, 9 zinc, 10 platinum, 5 osmium, 10 uranium producers, minimum exactly 1.0 ingot per plate (IE press, Create pressing, Mekanism stamper, NC pressurizer, MI compressor, MI hammer, PM and Embers 90 mB, Railcraft 4 for 4; AllTheOres and MI hammer recipes cost 2 ingots; MI double-ingot routes 1 double = 2 ingots for 2 plates). The Arc return is one ingot per plate, so the best round trip is break-even and costs 51,200 FE extra. Tag members: tin (AllTheOres, MI, Railcraft, NC), zinc (AllTheOres, Create Addition sheet, Railcraft, NC), platinum (AllTheOres, MI, NC), osmium (AllTheOres only), uranium (AllTheOres, IE, NC).

## Context
Osmium has no other plate-to-ingot route (only Productive Metalworks 90 mB melting), so it is the substantive gap. Tin, zinc, platinum and uranium already have NuclearCraft furnace and blasting plate-to-ingot recovery at 1:1 (and Embers/PM melting); the Arc recipe adds the paid IE route for consistency. Each file is separable if the lead wants osmium only.

## Unverified
Live IE matching and loading; that Almost Unified keeps the ingot output; throughput.

## Rollback
Remove the five overlays and reload recipes.
