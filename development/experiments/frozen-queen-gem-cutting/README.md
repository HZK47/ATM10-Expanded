# Frozen Queen gem cutting

GEAR-01 / GEAR-502. Integrated.195 has two distinct native Summit/Pinnacle Twilight Forest gems in the same chance pool. The original Gem of the Twilight Forest favors different weapon and tool choices. A Flawless Gem of the Frozen Queen first opens native Frosted control for bows and tridents. This gives a player with one already-earned late Twilight gem a targeted way to choose the other playstyle.

| Gem Cutting Table slot | Required input |
| --- | --- |
| Center | An ordinary Flawless Gem of the Twilight Forest |
| Top | Four Ice Bombs |
| Left | One Godforged Pearl |
| Right | One Aurora Block |

Press Cut to spend both the original gem and the reagents. One native Flawless Gem of the Frozen Queen replaces the original in the center. A base Alpha Yeti drop supplies six Ice Bombs. The palace's Aurora Block retains its native loot. The matching Flawless Forest gem is already a late Twilight Forest drop or a paid purity upgrade of one. The Godforged Pearl stays an additional cost. Lower- and higher-purity Forest gems, renamed or component-modified copies, and other gem families are outside the exchange. Stock purity recipes still use Gem Dust on the left. Native Perfect upgrading stays a separate step. Salvaging either Flawless gem returns the same native 4â€“7 Gem Dust and supplies no return cut.

The native Queen Flawless bow or trident effect applies Frosted II to the arrow target for 180 ticks with the original 500-tick effect cooldown. This is a ranged control choice and retains the Queen's other native socket-category tradeoffs. Both families remain unique per item. Neither the native gem registry, rarity, slot caps nor effect values are changed.

Build with `python -B development/experiments/frozen-queen-gem-cutting/build.py`. Both resources belong in the shared candidate overlay. The sources are relative to the pack root. Remove the two resources from a stopped matching profile for rollback. Already cut gems retain their original Apotheosis gem and purity identities. Minecraft and the actual JEI/Gem Cutting Table UI remain untested.
