# Materializer 0.1.11 (`atmxhnnmaterializer`): paid Spider route

Requirements: BIO-02, BIO-03 (REQ §10.1 to §10.3), tests T-BIO-03 and T-SAVE-01. Component key: `paid-ordinary-zombie` (replacement). It adds `depends_on: defective-spider-outcomes`.

## Player route
`/atmxmaterializer production spider prepare|status|debit|reconcile|release-industrial|release-training|release-industrial-discard|retire-no-refund`. This is the same route as Skeleton. You first need a personal natural Overworld Spider kill: a direct Survival melee finishing blow, recorded by authority 0.4.2 `NaturalSpiderDiscovery`. The route then needs a native Prediction Matrix in input, an exact bound HNN Spider Prediction in output and 128,000 FE. Hold a bound stock-tier `hostilenetworks:spider` Data Model in the off hand. HNN variants such as Cave Spider and Twilight spiders are refused.

Outcomes use the five original `atmxdzombie` tier rows, the single owning source, through `ZombieOutcome.roll`:
- **Managed success:** one exact native Spider, published through `SpawnAdmission.reserveSpider` under the shared claim and capacity checks.
- **Industrial defect:** one Light Gray Dye, or no output after `release-industrial-discard`.
- **Training defect:** one native Spider marked with `DefectiveSpider.mark` (`atmx_defective_spider_v1`). The bridge restricts its rewards through `DefectiveZombie.isRestricted`.
- **Complete failure:** no output.

`Spider.finalizeSpawn` makes a Skeleton jockey 1 time in 100. That unpaid rider is discarded before reservation (`SpiderOutcome.withoutUnpaidRider`). A tracked rider makes preparation fail without a roll.

## Changes from 0.1.10
- `HnnOrdinarySpecies` gains a third route, `SPIDER`. `other()` is replaced by `others()`, so one chamber still holds only one open attempt across all three routes. Spider journals are `data/atmx-hnn-spider-production-<position>-<UUID>.journal`. The chamber markers are `atmx_hnn_spider_production_selected` and `atmx_hnn_spider_production_debit_v1`.
- `ProductionMaterialization` registers the `spider` command node, applies the three-route open-attempt rule, and runs the rider check after `finalizeSpawn`.
- Metadata: version 0.1.11, `atmxspawnadmission [0.4.2]`, new `atmxdspider [0.1.0]`. All other members are byte-identical to 0.1.10. Zombie and Skeleton saves, journals, markers and commands are unchanged.
- The route uses only public authority API (`reserveSpider`, `matchesMaterializedSpider`, `NaturalSpiderDiscovery.hasPersonalDiscovery`). It adds no Mixin and no `@Invoker`.

## Exact inputs
- 0.1.10 `9233b6c1…`, read from all four Integrated.215 server archives. The archive SHA-256 values are checked against the 215 receipts.
- The 0.1.9 builder inputs (`hnn-skeleton-materialization/production`: `source_edits.py` and the Integrated.163 profiles).
- Authority 0.4.2 `a678f089…009c` and the bridge `atmxdspider` 0.1.0 `7a352d2b…ee54`, pinned in `bridge.json`.

## Build and evidence (static and detached only)
Run `py -3.13 -B development/experiments/claude-lead216-spider-chain/materializer/build.py`. It writes `testing/claude-lead216-spider-chain/materializer/atmx-hnn-zombie-materializer-0.1.11.jar` and `verification.json`. A second run gives byte-identical output.
- The 0.1.9 sources still reproduce every 0.1.10 class byte for byte. Only `HnnOrdinarySpecies`, `ProductionMaterialization` and the metadata change.
- The 0.1.9 bytecode order audits still pass. The new audit confirms that the Spider route calls `reserveSpider`, `matchesMaterializedSpider`, `DefectiveSpider.mark` and `hasMatchingMark`, `SpiderOutcome.tierOf` and `withoutUnpaidRider` after `finalizeSpawn`.
- Four detached fixtures PASS: the two Zombie fixtures, `SkeletonProductionReadback` and the new `SpiderProductionReadback`. The Spider fixture covers route names, the journal prefix, cross-species journal and saved-debit refusal, the three-route open-attempt set and the once-only journal.

## Unverified
- Minecraft was not launched, so loader execution, command registration, actual Spider publication, jockey suppression on a live entity, reward restriction on a live defective Spider and restart reconciliation are all unverified.
- A Spider is 1.4 blocks wide, so receiving-pad clearance with the shared placement check needs a runtime test.
- On Hard difficulty, `finalizeSpawn` can give a Spider a vanilla potion effect. This is native behavior and is kept.
- A Field Manual entry for the `spider` command is not included. It needs a category and sortnum from the Field Manual owner.

## Rollback
Before rollback, finish or `retire-no-refund` every Spider attempt and remove any live marked Spider. Then restore the 215 `paid-ordinary-zombie` definition together with the 215 authority and its dependents. Zombie and Skeleton data need no migration.
