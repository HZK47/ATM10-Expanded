# Progressive anvil experiment

The add-on registers Allthemodium, Vibranium, Unobtainium, Stellar and Transcendent anvils alongside the vanilla iron tier. The server computes the application limit from the original enchantment maximum and the installed Apothic configuration. A known book can transfer its level at the appropriate tier. Ordinary combining cannot create a new above-original level.

The Transcendent allowlist covers the four vanilla Protection variants and Density with Breach. Other compatibility uses the installed game rules. Native Survival anvil costs are preserved, with an additional checked cost for newly applied levels above the original maximum. Increasing an enchantment from an existing advanced level charges the difference in its additional point cost. The displayed level-equivalent cost rounds upward and the installed Apothic payment logic debits it. Costs outside the integer point range are rejected.

Run python -B development/tools/build_progressive_anvils.py from the project root. The builder uses the existing locked ATM10 8.6 libraries and writes the experimental JAR below testing/mod-builds. Its recipes and models reference the installed pack's item IDs, anvil geometry and material textures. It ships no upstream assets or binaries.

Use a fresh expanded-progressive-anvils-* instance prepared with development/tools/stage_server.py, then run development/tools/test_progressive_anvils.py with the instance name. The fixture uses the native server menu with a synthetic internal player. It tests the tier thresholds, oversized donors, preservation, allowlisted compatibility and point debit. Authenticated UI behavior, gameplay tuning and discovery-source integration remain separate acceptance checks.
