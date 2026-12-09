# Dimensional Eye Routes

The existing End Remastered progression now has five optional alternate discovery paths. The twelve-distinct-eye requirement, personal first entry, prior loot, boss gates and quests keep their existing behavior.

| Pre-End dimension | Native chest | Existing publisher reward |
| --- | --- | --- |
| Twilight Forest | Lich Tower libraries and studies | Magical Eye, 10% per roll |
| Undergarden | Catacombs | Undead Soul, 25% per roll |
| Otherside | Ancient Temple apex or storage | Sculk Eye, 4% per roll |
| Moon | Large dungeon chest | Cold Eye, 70% per roll |
| Mars | Temple chest | Old Eye, 15% per roll |

The existing Productive Bees Forgotten Bee egg roll remains in the Catacombs. Its pinned additive modifier is independent of the Soul roll.

A Twilight Forest portal uses a diamond. The Undergarden catalyst uses copper, stone and an Ender Pearl. The Otherside route follows the Warden gate. A steel tier-one rocket reaches the Moon and a Desh tier-two rocket reaches Mars. None of the five alternatives requires prior End entry. The Soul still needs the native Undead Eye recipe with a Ghast Tear, Phantom Membrane, Bone and Rotten Flesh.

Each modifier requires the installed source and publisher mods, the exact queried chest table, and the actual loot origin's dimension. The last condition keeps the route in its named dimension when other providers reuse or import that table. The locked NeoForge add-table modifier rolls the publisher pool directly. The locked Lootr filler supplies the original container realm and location to the normal loot pipeline. Actual rolls, structure generation, OpenLoader boot and multiplayer are live acceptance checks.

The packaged End Progression component already owns the global loot modifier index. The verified successor keeps the same owner and existing data pack. It appends the new modifier IDs to the three existing ones. It adds five new files and changes only that existing index. The project-owned gate JAR, original publishers, progression flags, edits to quests and Stronghold config retain their earlier bytes.

From the workspace root, run this command.

    python -B development/experiments/exploration-loot-integrated208/build.py

The isolated output contains the generated members, archive, verification receipt and exact plan proposal for each Integrated.208 variant. A proposal includes that variant and replaces only its pinned End Progression definition. These are static checks. No game was launched.

The change applies when a chest still has native loot to generate. Generated inventories retain their existing items. To roll back, stop the matched profiles and restore the previous package. Players keep native Eyes already found.
