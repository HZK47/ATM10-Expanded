# Goety and Apotheosis gem compatibility

GEAR-01, MAGIC-01 and AUD-03. Apotheosis and Goety each ship a complete definition for the same 21 gems. Placebo's native loader selects a whole resource at each ID. The compatibility pack makes that selection explicit and preserves the ordinary Apotheosis gem progression.

The merged definitions start with Apotheosis 8.9.0 and append the one matching Dark Wand bonus from Goety 3.2.3. Lunar retains its bow and trident anti-gravity. Mage Slayer retains the original equipment bonuses. Inferno retains the Apothic Enchanting requirement. Endersurge uses the native complement holder set for Sharpness and gives Dark Wands their own Void Potency. The English tooltip explains that partition.

Run `python -B development/experiments/goety-apotheosis-gem-compat/build.py` from the workspace. It uses the exact four local Integrated.205 pairs and their locked providers and emits the private overlays under `testing/goety-apotheosis-gem-compat-build`. The existing KubeJS data layer applies the definitions after the mod bundles on both sides.

The component keeps canonical gem IDs, purities, drop conditions, socket state, and equipment metadata. Roll back with the previous matched package while stopped. Integrated client and dedicated server verification still require a game launch and reload.
