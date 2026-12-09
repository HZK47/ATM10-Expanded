# Metadata successors for spawn authority 0.4.2

Requirements: BIO-02, BIO-03. Only `META-INF/neoforge.mods.toml` changes in each JAR (own version and one exact pin); every other member is byte-identical (checked).

| Component key | Mod ID | Version | Pin |
| --- | --- | --- | --- |
| `paid-ignis-rematch` | `atmxignisrematch` | 0.1.3.1 -> 0.1.3.2 | `atmxspawnadmission [0.4.2]` |
| `enrolled-spawner-tiers` | `atmxspawnertiers` | 0.1.5.1 -> 0.1.5.2 | `[0.4.2]` |
| `industrial-paid-mob-duplicator` | `atmxduplicatorpaid` | 0.2.0.1 -> 0.2.0.2 | `[0.4.2]` |
| `apothic-zombie-conversion-custody` | `atmxapothicconversion` | 0.1.0.1 -> 0.1.0.2 | `[0.4.2]` |
| `managed-mob-tool-custody` | `atmxmanagedmobcustody` | 0.1.0.1 -> 0.1.0.2 | `[0.4.2]` |
| `apothic-skeleton-conversion-custody` | `atmxapothicstray` | 0.1.0.1 -> 0.1.0.2 | `[0.4.2]` |
| `harbinger-emp-commission` | `atmxharbingeremp` | 0.1.0.1 -> 0.1.0.2 | `atmxignisrematch [0.1.3.2]` (seventh cascade member: it pins Ignis exactly) |
| `paid-ordinary-zombie` (interim) | `atmxhnnmaterializer` | 0.1.10 -> 0.1.10.1 | `[0.4.2]`; superseded by materializer 0.1.11 |

Inputs: the bundled JARs in all four Integrated.215 server archives (identical bytes across variants; archive SHA-256 checked against the 215 receipts) and authority 0.4.2 `a678f089…009c`. Reuses `hnn-skeleton-materialization/consumer-compatibility/build.py` (`make_successor`, ABI `check_symbols`).

Run `py -3.13 -B development/experiments/claude-lead216-spider-chain/consumers/build.py`. Output and `verification.json` are in `testing/claude-lead216-spider-chain/consumers/`. A second run is byte-identical.

Verified (static): every class and member reference from each consumer into the authority (or Ignis) resolves with the same descriptor in 0.4.2; the Spawner Tiers string Mixin target `publishApothicSpawn` is unchanged; origin readers still use `atmx_physical_spawn_origin`; each new pin reads back.
Unverified: loader dependency resolution in a real launch. Rollback: restore all nine 215 definitions together.
