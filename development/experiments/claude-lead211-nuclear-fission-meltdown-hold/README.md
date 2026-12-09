# Fission meltdown hold (Mekanism Generators)

MP-03 (section 17.3). Upstream `config/Mekanism/generators.toml` keeps `fission_reactor.meltdowns.enabled = true` with an explosion `radius = 8.0` and `radiationMultiplier = 50.0`. An over-limit Mekanism Fission Reactor can therefore blow a hole in neighboring land and spread radiation, with no regard for claims. Section 17.3 asks to disable unrestricted destructive nuclear gameplay on cooperative servers, to prefer controlled reactor shutdown over catastrophic failure, and to preserve legitimate nuclear industry. This is the pack's own supported reactor (the Reactor Workshop and Fission Local Observer quests), so it is not an extra nuclear mod.

## Change

One full-file overlay of `config/Mekanism/generators.toml`. The only difference from the upstream file (SHA-256 `8e732ae6ab7114f6b06ddd5b5ebca8f98c110637cfb581ebbe4f510f508c945a`, identical in ServerFiles-8.6 and the client pack) is `[fission_reactor.meltdowns] enabled = false`. Every other byte, including CRLF endings, is unchanged. Mekanism's own comment states the effect: with meltdowns disabled the reactor force-turns itself off and cannot restart until damage is back to safe levels.

I confirmed that in the MekanismGenerators 10.7.19.85 bytecode (`0e5783b1...ba4ac`). `FissionReactorMultiblockData` reads `fissionMeltdownsEnabled` in two places. When it is false the reactor calls `setForceDisable(true)` instead of `createMeltdown`. Reactor construction, burn, heat, coolant and waste rules are untouched.

## Files

- `verify.py`: generates the overlay under `testing/claude-lead211-nuclear/config/Mekanism/generators.toml` and checks it. It pins the upstream hashes, the JAR, and the Integrated.211 and .212 receipts, ZIPs and shared locks (all eight variants) by SHA-256. It checks that the destination is neither an overlay nor an upstream config replacement in any of them. It composes each 211 variant in memory and compares the bytes on both sides, and it writes `testing/claude-lead211-nuclear/verification.json`.
- `proposed-plan.json`: component `fission-meltdown-hold`, requires `mekanismgenerators` 10.7.19, one overlay with `sha256` and `upstream_sha256`, and the preview.20 parent. No other component owns this file.

## Rollback and live checks

Drop the component. A world needs nothing else. Existing reactors continue as ordinary reactors.

Static evidence only: no Minecraft launch. Not yet verified at runtime are the actual force-shutdown behavior, the restart after cooling, the other Mekanism radiation sources, and that the explosion would otherwise have crossed a claim. Meltdown-related guide text in 211 (the fission hall note) says only that the hall is not proven meltdown containment, so it stays accurate. This does not address Mekanism's separate global radiation from waste items.
