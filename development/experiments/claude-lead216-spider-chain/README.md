# BIO-03 Spider chain (lead216): authority 0.4.2, dependent successors, materializer 0.1.11

Requirements: BIO-02, BIO-03. Basis: Integrated.215 (all four variants), parent preview.20. Server-only; no client change.

| Stage | Directory | Artifact | SHA-256 |
| --- | --- | --- | --- |
| 1 | `authority/` | `atmxspawnadmission` 0.4.2 | `a678f0899ddaab4dfff7065877eaabf520fb0f35f4336b13f3a536805b51009c` |
| 2 | `consumers/` | 7 metadata successors + interim materializer 0.1.10.1 | see `consumers/README.md` |
| 3 | `materializer/` | `atmxhnnmaterializer` 0.1.11 | `396947aebb22b0dd65dafe26f927b98081d22734167eb2c83192e956042fa201` |
| 4 | `../claude-lead211-defective-spider/` | `atmxdspider` 0.1.0 (unchanged, rebuilt byte-identical) | `7a352d2b8ed3bf64f9859e006aa8f080d525fe64291162c79d94dfcf0b30ee54` |

Proposals (written and checked by `make_plans.py`; `previous_sha256` from `build_candidate.load_plan` of each 215 variant, definitions identical across variants):
- `superseded-plan-authority{,-mobility-1,-skyfall-1,-stellar-1}.json`: stages 1-2 only with the interim materializer 0.1.10.1. Superseded: the spider plans were integrated in Integrated.217. Do not select.
- `proposed-plan-spider{,-mobility-1,-skyfall-1,-stellar-1}.json`: stages 1-3 (materializer 0.1.11 instead of 0.1.10.1). Compose together with `proposed-plan-spider-bridge.json` (new component `defective-spider-outcomes`).

Build order: `authority/build.py`, `consumers/build.py`, `materializer/build.py`, then `make_plans.py`. Each build refuses to overwrite changed output, so a second run proves byte reproducibility. Minecraft was not launched. Rollback: restore all ten 215 definitions together and drop the bridge component (see each README).
