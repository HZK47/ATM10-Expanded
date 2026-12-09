# Cobalt Supply Workshop

This optional FTB Quests chapter is for RES-01, RES-02 and QUEST-03. It connects the original Cobalt ore and Infusion Altar to the selected renewable Cobalt crop, a Hopper Botany Pot and Crafter, the paid NuclearCraft Rock Crusher, and five fission Heat Sinks.

Four non-consuming item tasks require one Cobalt Seed, 12 Raw Cobalt, 20 Cobalt Dust, and five Cobalt Heat Sinks in that order. The tasks recognize legitimate items from other native routes. The English walkthrough explains how to observe the actual farm and crusher output. It gives the exact stock alternatives and highlights the single-machine power and yield tradeoff. It also links the original Infusion Altar quest without gating on its state.

Install the two shared `config/ftbquests/quests` files together. Dependencies are the selected Integrated.194 FTB Quests and FTB Library, Mystical Agriculture with the Cobalt Cultivation configuration, Botany Pots Mystical and the Cobalt Rock Crusher Batches overlay with NuclearCraft. Gameplay data and original quest IDs stay intact. Roll back by removing the two files from both sides at a stopped profile. Existing owner progress for the four optional IDs can remain in its native save.

Run `python -B development/experiments/quest-navigation/cobalt-workshop/verify.py` from the workspace. The verifier checks provider and selected overlay provenance, the exact paired FTB graph and English SNBT through the installed FTB Library parser, task items, no consumption, and result archive bytes. No Minecraft launch is part of this proof.