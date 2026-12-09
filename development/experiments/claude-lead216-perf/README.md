# Client render fast paths (client-render-fast-paths)

Requirements: PERF-04 (19.4 supported config of existing mods first). Tests: T-PERF-01..03 (runtime PENDING).
Baseline: Integrated.214 (Client SHA-256 e40f594b...f469b, Server a6d52cff...fcfd), parent Preview.20. Static verification only; no Minecraft launch.

## Change (3 boolean values, 2 full-file replacements, CRLF preserved)
- `config/amendments-client.toml` (upstream SHA 46708e35...831a4, equal in ServerFiles): `fast_lanterns` false -> true, `fast_hooks` false -> true. Overlay SHA 3a28ba86...bdeba.
- `config/supplementaries-client.toml` (upstream SHA 6e80b6be...1d6, equal in ServerFiles): `fast_buntings` false -> true. Overlay SHA c6440a9f...7640.
No other byte differs. Side omitted (both); client-only render options, inert on the server.

## Rationale
Mod-documented options (Amendments 2.2.7, Supplementaries 4.1.1): wall lanterns and tripwire hooks switch from animated block-entity renderers to plain block models ("render much faster"); buntings use normal block models instead of animated ones (default only does this at distance). They remove block-entity renderer cost in large builds and lantern-lit bases. No gameplay, recipes, registries, worldgen or saved data change. Cost (documented): lanterns lose the swing animation, hooks show held items static, buntings lose sway animation.

## Rejected
ModernFix: dynamic_entity_renderers (documented crashes with some mods), clear_mixin_classinfo ("compatibility reasons"; pack carries many project mixins), deduplicate_location (documented load-time cost, small RAM), deduplicate_climate_parameters (about 2 MB, slows reload), packet_leak / missing_block_entities / debug options. All other perf mixins are already default-on; the ModernFix file is also already overlaid by modernfix-item-render, so it would collide. FerriteCore has no shipped config; its only opt-in options (neighbor table populate) are crash-prone. AE2 has no client render limit; its server tick values affect behaviour. Left alone as deliberate ATM choices: IE increasedTileRenderdistance=1.5, FramedBlocks detailedCulling.

## Verification (static)
`py -3.13 -B development/experiments/claude-lead216-perf/verify.py`: pins 214 ZIP hashes; both upstream copies match pins; overlays differ from upstream only on the intended key values with CRLF kept; plan hashes/parent correct; neither Integrated.214 ZIP ships these files; no candidate plan references them.

## Unverified
Runtime: visual look of lanterns/hooks/buntings, FPS effect (unmeasured). Measurement plan: client A/B in a base with 100+ wall lanterns and buntings, Spark/F3 frame time, three runs.

## Rollback
Omit the plan from the candidate; files return to upstream hashes. Players can toggle the options in the mod config screens.
