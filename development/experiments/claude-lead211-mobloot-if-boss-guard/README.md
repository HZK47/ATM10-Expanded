# Industrial Foregoing boss guard (BIO-05)

Requirement: BIO-05 (10.5), no boss duplication or Looting farming without a fight. Independent of `claude-lead211-mobloot-boss-spawn-tags` (MGU). Tests: T-BIO-01..05 (runtime PENDING). Baseline: Integrated.211, parent Preview.20. Static verification only. No Minecraft launch.

## Findings from the pinned Industrial Foregoing 1.21-3.6.39 jar (bytecode)
- `MobImprisonmentToolItem.capture` already refuses any entity in NeoForge `c:bosses` (and players, dead mobs) before consulting its own blacklist. The tool therefore cannot imprison the bosses in `#c:bosses` natively. No config is needed.
- `MobImprisonmentToolItem.getEntityFromStack(..., duplicator=true)` (the only call from `MobDuplicatorTile`, with the flag true) refuses a stored entity whose type is in `industrialforegoing:mob_duplicator_blacklist`. Upstream that tag is empty. A stack that holds a boss through some other route (creative or command-made, an older save, another mod writing the same data component) would be duplicated.
- Native tags: `industrialforegoing:mob_imprisonment_tool_blacklist` (empty), `mob_duplicator_blacklist` (empty), and `mob_crusher_blacklist` (Ender Dragon; not touched). The IF configs under `config/industrialforegoing/` carry no entity blacklist, so the tag is the only hook and no full-file overlay with `upstream_sha256` applies.

## Change (data only)
OpenLoader pack `atmx_if_boss_guard` (`pack_format` 48) with two additive tags (`replace:false`), each `["#c:bosses"]`:
- `mob_duplicator_blacklist`: the real new protection, closing the Duplicator path.
- `mob_imprisonment_tool_blacklist`: redundant with the tool's hard-coded boss check today. It is defense in depth if that check changes, and it makes the policy visible in data. It can be dropped from the plan without loss.

The plan has one component, `if-boss-guard`, `requires` `industrialforegoing 1.21-3.6.39` and `depends_on` `dimensional-bosses` (the project-added Bosses of Mass Destruction supply four `c:bosses` entries). All destinations are new files.

## Verification (static)
`py -3.13 -B development/experiments/claude-lead211-mobloot-if-boss-guard/verify.py` checks: pins for the 211 client/server ZIPs, the IF jar and the BOMD jar; upstream tags do not contain `#c:bosses`; the tool class references `BOSSES`, both blacklists; the duplicator tile calls `getEntityFromStack`; both tag keys exist in `IndustrialTags$EntityTypes`; overlay content; plan parent, `requires`, `depends_on`; no destination or IF tag path in either 211 ZIP and no collision with any plan; `dimensional-bosses` is selected in the 211 receipt. Result: 0 failures.

## Unverified
Whether the Duplicator's `duplicator` argument flag is true at runtime in every branch (two calls found, both pass true); tag reload through OpenLoader; behavior with boss stacks created by commands. Runtime test: give a Mob Imprisonment Tool stack holding `cataclysm:ignis` by command in a disposable world, place it in a Mob Duplicator, expect no spawn. A normal mob stack should still duplicate.

## Rollback
Omit the component or delete `config/openloader/packs/atmx_if_boss_guard`. No saved data changes.
