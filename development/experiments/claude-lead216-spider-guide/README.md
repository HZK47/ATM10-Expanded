# Field Manual entry: paid Spider materializer route

Requirements: BIO-02, BIO-03 (player-facing guide for the paid Spider route). Component key: `hnn-paid-spider-guide`. It is a new component.

- Entry: `kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/hnn_paid_spider_route.json` (entry id `hnn_paid_spider_route`). Category `atm10expanded:operations` with no sortnum, as assigned by the Field Manual owner a289d306ab9ae71d8.
- The entry has three text pages: discovery and preparation; payment, save and confirmation; release outcomes.
- `depends_on`: `paid-ordinary-zombie` (materializer 0.1.11 in `claude-lead216-spider-chain/proposed-plan-spider*.json`), `defective-spider-outcomes` and `field-manual`. `requires`: `patchouli` 1.21.1-93-NEOFORGE. Ship it only together with the Spider chain. Without 0.1.11 the `spider` command does not exist.

Verify with `py -3.13 -B development/experiments/claude-lead216-spider-guide/verify.py`. It checks the Patchouli shape and category. It also checks every command, the cost, the three-route open-attempt rule, the rider rule and the outcome items against the materializer 0.1.11 sources.

Not verified: in-game rendering, page overflow and the Patchouli reload. Minecraft was not launched.

Rollback: remove the overlay. No saved data is involved.
