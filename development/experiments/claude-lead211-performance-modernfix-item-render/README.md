# ModernFix faster_item_rendering (client)

Requirements: PERF-04 (19.4 optimization hierarchy, supported config of an existing performance mod first). Tests: T-PERF-01..03 (runtime benchmark PENDING).
Baseline: Integrated.211, parent Preview.20. Status: static verification only. No Minecraft launch.

## Change
One appended line in the client's `config/modernfix-mixins.properties`:
`mixin.perf.faster_item_rendering=true`. Upstream (ATM10 8.6 `overrides/config/modernfix-mixins.properties`, SHA-256 `7ba37bcb...a11a859`) is byte-identical to the ServerFiles copy and keeps its existing overrides (`mixin.perf.dynamic_resources=true`, `stability_level=BETA`). Overlay SHA-256 `17c681e3...9821c6`. Side: omitted (ships to both client and server; build_candidate supports only both or server). The option is a client-render Mixin, so it is inert on a dedicated server.

## Rationale
ModernFix 5.27.27 (the pinned provider) describes the option as: avoid rendering the sides of items in GUIs, as vanilla does; it can triple FPS with a JEI/REI-style mod on weaker GPUs when many items are visible. The pack has several thousand items and large JEI/EMI/AE2 terminal grids, so GUI item rendering is a likely client hotspot. It is off by default only because it is new and little-tested. It changes no gameplay, recipes, registries or saved data. Fully supported config key, no new mod, no Mixin of ours.

## Verification (static)
`py -3.13 -B development/experiments/claude-lead211-performance-modernfix-item-render/verify.py` checks: both upstream copies hash to the pin; the overlay is upstream plus appended lines only; the sole key difference is the intended key; no CR bytes; the plan parent, hash and `upstream_sha256` match and the side key is absent; no candidate plan under `development/packaging/candidates` mentions this destination; and no Integrated.211 manifest mentions it. Also confirmed: neither Integrated.211 ZIP contains any ModernFix or FerriteCore file (mods are CurseForge references), so there is no overlay or `upstream_config_replacements` collision.

## Unverified
Whether the option works with this pack's item renderers (Sodium, Iris, ImmediatelyFast, modded GUI items with custom renderers). Likeliest failure per the mod: items invisible or oddly drawn in GUIs. FPS effect unmeasured.

## Measurement plan (PENDING)
Client, same world and window size, A/B with and without the line. Open the JEI/EMI item list (all items, scrolled), an AE2 terminal with a full grid and a large chest GUI. Record GUI FPS and frame time (F3 or Spark client) for 60 s each, three runs. Visual check: enchanted, tool, block, armor, Mekanism, AE2 and Create items, plus modded special-renderer items (Ars Nouveau, Iron's Spells, Mekanism jetpack). Pass: no missing or wrong item icons and no regression in FPS.

## Rollback
Do not include the plan in the candidate, or delete the appended line (the file then equals upstream, hash `7ba37bcb...`). Players can also toggle it in the ModernFix config screen. No world or save impact.
