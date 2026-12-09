# Lead 216 Integrated.216 quests (`lead216-quests-216`)

QUEST-02 coverage for five Integrated.211 to .214 additions with no quests yet. A new component, so `lead211-quests-215` and earlier stay frozen.

One optional chapter, `atmx_lead216_integrated_216_guides` (group `7151F58F79E0DD2D`, order_index 205), with 6 quests, 12 tasks and 3 links. Tasks are possession or checkmark only. No rewards, every quest is optional.

| Topic (source) | Component key in `depends_on` | Quests | Original quest linked |
| --- | --- | --- | --- |
| Oritech frame machines and hunter mode (`claude-lead211-permissions-oritech-frame-claims`) | `oritech-frame-claims` | 2 | Hurting Mobs `01C0DC225CB25A0C` |
| Laser Arm claim rule (`claude-lead211-permissions-oritech-laser-claims`) | `oritech-laser-claims` | 1 | Enderic Laser `35BC118040E7428F` |
| NuclearCraft fission bomb section hold (`claude-lead211-energy-section-writers`) | `nuclearcraft-fission-void-observer` | 1 | none exists |
| Field Manual armor wards and mace sockets (`claude-lead211-defense-guide`) | `field-manual-armor-wards-and-mace-sockets` | 1 | none exists |
| CraftOS Create stress monitor (`claude-lead211-controls-create-stress`) | `computercraft-create-stress-monitor` | 1 | Stress `48BE7DAC5082044D` |

`depends_on` also lists `lead211-quests-215`, because the IDs were proven unique against it. The 214 guide chapter already has two stress monitor quests (`4C558E707BA1D318`, `267E2C4041B7FCB8`), so the stress quest here overlaps them. Drop it if that is unwanted. Player text comes from each source's README. No original quest depends on a new one.

## Reproduce

```
py -3.13 -B development/experiments/claude-lead216-quests/build.py --check
py -3.13 -B development/experiments/claude-lead216-quests/verify.py --parser
```

`verify.py` pins the Integrated.214 server ZIP (`a6d52cff...fcfd`, from the 214 audit), treats the 214 package plus the `lead211-quests-215` component as installed content, and proves: SNBT parses, new IDs are unique against every installed object ID, the 4,893 original quests, links and dependencies resolve, no file or lang key collides, order_index is above every existing group chapter, and the locked FTB Library parser accepts the composed tree (127 chapters, 5,031 quests, 303 links). `--parser` writes `testing/claude-lead216-quests/parser-216/`; delete it before repeating.

Unverified: FTB GUI layout, lang loading and click-through in game; the sources' own runtime gaps still apply. The Pu 239 Bomb icon is the only NuclearCraft bomb block, assumed to be the fission bomb. Rollback: remove the component and rebuild. No save data.
