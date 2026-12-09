# Iron Furnaces Prismarine fuel hold

ENERGY-01 and REPL-02. The shared KubeJS server script removes `ironfurnaces:generator_blasting/prismarine` from a host's loaded recipe set. The selected project data pack supplies this ID at 27,000 FE per Prismarine Shard. The stock publisher supplies the same ID at 40,000 FE, so keep the existing data overlay and remove the exact resolved ID.

## Basis

The selected standard and three optional Integrated.209 pairs retain the same native route. A placed Clay Block over Malum Blighted Earth converts one-to-one to Prismarine. The native rite replaces one material block and uses the catalyst as a fixture. Immersive Engineering then turns one Prismarine into four Shards for 3,200 FE. The inherited Fuel augment lengthens a 27,000-FE burn to 54,000 FE, giving 216,000 FE gross per Clay Block. Dearer direct paid Clay Balls and Mud already cover that cost. Cheaper paid Dirt can become Clay through native water and Mud conversion, and existing Cobblestone, Gravel and Sand routes can reach the same endpoint.

The script changes only the exact fuel recipe. Malum, powder and crafting uses, Prismarine sourcing, other Iron Furnaces fuels, and all item recipes retain their selected definitions. The generator continues honoring a lot it already debited, using the saved remaining burn and existing bounded credit. A new Shard becomes ineligible for this fuel recipe after reload. Already loaded fuel slots may still hold a Shard as an item.

The named route audit found no second explicit Prismarine or Prismarine Shard fuel in reviewed generator and furnace-fuel definitions. Broader conversions into other fuels remain separate. The native detached fixture covers the selected Iron Furnaces blasting family and the stock same-ID fallback.

## Reproduce and select

```powershell
python -B development/experiments/iron-furnaces-prismarine-fuel-hold/build.py
```

The build pins all four exact Integrated.209 archive pairs, their shared locks, the relevant providers, and both selected overrides. The detached Java fixture reads the actual server script in KubeJS Rhino, checks the native exact-ID filter, decodes the 12 generator recipes with the publisher codec, and confirms that fresh or cached Prismarine lookups fail after the filter while all 11 sibling recipes survive. It calls the selected fuel conservation helper for a positive saved remaining burn and a spent burn. Native reload, running generator behavior and gameplay throughput still need live verification.

The generated component proposal adds one shared overlay. Roll back by removing that overlay and reloading or restarting the stopped server with its known candidate files. Original recipe data and saved fuel counters remain compatible.
