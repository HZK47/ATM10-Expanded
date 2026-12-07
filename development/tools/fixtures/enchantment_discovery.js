// Disposable witness for the targeted Tombstone discovery gate.
const AtmxDiscoveryRegistries = Java.loadClass('net.minecraft.core.registries.Registries')
const AtmxDiscoveryBuiltin = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const AtmxDiscoveryId = Java.loadClass('net.minecraft.resources.ResourceLocation')
const AtmxDiscoveryPosition = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxDiscoveryHelper = Java.loadClass('dev.shadowsoffire.apothic_enchanting.table.ApothEnchantmentHelper')
const AtmxDiscoveryStats = Java.loadClass('dev.shadowsoffire.apothic_enchanting.table.EnchantmentTableStats')
const AtmxDiscoveryCollections = Java.loadClass('java.util.Collections')
let atmxDiscoveryRan = false

function atmxDiscoveryCheck(ok, detail) {
    if (!ok) throw new Error(detail)
}

ServerEvents.tick(event => {
    if (atmxDiscoveryRan) return
    try {
        var server = event.server
        var level = server.overworld()
        var marker = new AtmxDiscoveryPosition(7, 200, 1)
        if (!level.isLoaded(marker)) return
        var block = String(AtmxDiscoveryBuiltin.BLOCK.getKey(level.getBlockState(marker).getBlock()))
        if (block !== 'minecraft:emerald_block') return
        atmxDiscoveryRan = true

        var registry = server.registryAccess().registryOrThrow(AtmxDiscoveryRegistries.ENCHANTMENT)
        var plagueId = AtmxDiscoveryId.parse('tombstone:plague_bringer')
        var plague = registry.getHolder(plagueId).orElseThrow()
        var tags = []
        for (var tag of plague.tags().toList()) tags.push(String(tag.location()))
        atmxDiscoveryCheck(tags.includes('tombstone:enchantments'), 'The native Tombstone enchantment group was lost')
        atmxDiscoveryCheck(!tags.includes('minecraft:in_enchanting_table'), 'Plague Bringer still belongs to ordinary table sources')
        atmxDiscoveryCheck(!tags.includes('minecraft:tradeable'), 'Plague Bringer still belongs to ordinary trade sources')
        atmxDiscoveryCheck(!tags.includes('minecraft:treasure'), 'Apothic treasure-table bypass remains available')
        for (var treasure of [false, true]) {
            var stats = new AtmxDiscoveryStats(50, 0, 0, 3, AtmxDiscoveryCollections.emptySet(), treasure, false)
            var choices = AtmxDiscoveryHelper.getPossibleEnchantments(registry.asLookup(), Item.of('minecraft:iron_sword'), stats).toList()
            var sharpness = false
            for (var entry of choices) {
                var id = String(entry.unwrapKey().orElseThrow().location())
                atmxDiscoveryCheck(id !== 'tombstone:plague_bringer', 'The actual table candidate set included Plague Bringer')
                if (id === 'minecraft:sharpness') sharpness = true
            }
            atmxDiscoveryCheck(sharpness, 'Ordinary sword enchanting was lost')
        }
        console.info('ATMX_DISCOVERY_PASS: native table options and trade membership exclude Plague Bringer')
    } catch (error) {
        atmxDiscoveryRan = true
        console.error('ATMX_DISCOVERY_FAIL: ' + error)
    }
})