// Disposable witness for the real server-side AnvilMenu, without any authenticated account.
const AtmxAnvilMenu = Java.loadClass('net.minecraft.world.inventory.AnvilMenu')
const AtmxAnvilAccess = Java.loadClass('net.minecraft.world.inventory.ContainerLevelAccess')
const AtmxAnvilFake = Java.loadClass('net.neoforged.neoforge.common.util.FakePlayerFactory')
const AtmxAnvilPos = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxAnvilRegistries = Java.loadClass('net.minecraft.core.registries.Registries')
const AtmxAnvilBlocks = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const AtmxAnvilId = Java.loadClass('net.minecraft.resources.ResourceLocation')
const AtmxAnvilEnchant = Java.loadClass('net.minecraft.world.item.enchantment.EnchantmentHelper')
const AtmxAnvilXp = Java.loadClass('dev.shadowsoffire.placebo.util.EnchantmentUtils')
const AtmxAnvilRule = Java.loadClass('org.atm10expanded.anvils.AnvilTier')
let atmxAnvilRan = false

function atmxAnvilCheck(test, message) {
    if (!test) throw new Error(message)
}

function atmxAnvilStock(item, enchant, strength) {
    var stack = Item.of(item)
    if (enchant != null) AtmxAnvilEnchant.updateEnchantments(stack, mutable => mutable.set(enchant, strength))
    return stack
}

function atmxAnvilMake(level, player, x, left, right) {
    var access = AtmxAnvilAccess.create(level, new AtmxAnvilPos(x, 200, 1))
    var menu = new AtmxAnvilMenu(2, player.getInventory(), access)
    menu.getSlot(0).set(left)
    if (right != null) menu.getSlot(1).set(right)
    return menu
}

function atmxAnvilStrength(stack, enchant) {
    return AtmxAnvilEnchant.getEnchantmentsForCrafting(stack).getLevel(enchant)
}

ServerEvents.tick(event => {
    if (atmxAnvilRan) return
    try {
        var server = event.server
        var level = server.overworld()
        var marker = new AtmxAnvilPos(7, 200, 1)
        if (!level.isLoaded(marker)) return
        if (String(AtmxAnvilBlocks.BLOCK.getKey(level.getBlockState(marker).getBlock())) !== 'minecraft:gold_block') return
        atmxAnvilRan = true
        var registry = server.registryAccess().registryOrThrow(AtmxAnvilRegistries.ENCHANTMENT)
        var protection = registry.getHolder(AtmxAnvilId.parse('minecraft:protection')).orElseThrow()
        var player = AtmxAnvilFake.getMinecraft(level)
        var thresholds = [4, 4, 5, 7, 8, 8]
        for (var i = 0; i < thresholds.length; i++) {
            var accepted = atmxAnvilMake(level, player, i, Item.of('minecraft:diamond_chestplate'),
                atmxAnvilStock('minecraft:enchanted_book', protection, thresholds[i]))
            atmxAnvilCheck(atmxAnvilStrength(accepted.getSlot(2).getItem(), protection) === thresholds[i], 'Tier rejected its intended limit: ' + i)
            var refused = atmxAnvilMake(level, player, i, Item.of('minecraft:diamond_chestplate'),
                atmxAnvilStock('minecraft:enchanted_book', protection, thresholds[i] + 1))
            atmxAnvilCheck(refused.getSlot(2).getItem().isEmpty(), 'Tier accepted or downgraded an oversized book: ' + i)
            console.info('ATMX_ANVIL_BOUNDARY tier=' + i + ' approved=' + thresholds[i])
        }

        var gear = atmxAnvilStock('minecraft:diamond_chestplate', protection, 6)
        var synthesis = atmxAnvilMake(level, player, 5, gear, atmxAnvilStock('minecraft:enchanted_book', protection, 6))
        atmxAnvilCheck(synthesis.getSlot(2).getItem().isEmpty(), 'Highest tier discovered an unowned level from two matching inputs')
        var rename = atmxAnvilMake(level, player, 0, atmxAnvilStock('minecraft:diamond_chestplate', protection, 8), null)
        rename.setItemName('Preserved')
        atmxAnvilCheck(atmxAnvilStrength(rename.getSlot(2).getItem(), protection) === 8, 'Iron anvil erased an existing advanced enchantment')

        var defenses = ['protection', 'fire_protection', 'blast_protection', 'projectile_protection']
        for (var first = 0; first < defenses.length; first++) {
            for (var second = first + 1; second < defenses.length; second++) {
                var a = registry.getHolder(AtmxAnvilId.parse('minecraft:' + defenses[first])).orElseThrow()
                var b = registry.getHolder(AtmxAnvilId.parse('minecraft:' + defenses[second])).orElseThrow()
                var regular = atmxAnvilMake(level, player, 4, atmxAnvilStock('minecraft:diamond_chestplate', a, 4),
                    atmxAnvilStock('minecraft:enchanted_book', b, 4))
                var exceptional = atmxAnvilMake(level, player, 5, atmxAnvilStock('minecraft:diamond_chestplate', a, 4),
                    atmxAnvilStock('minecraft:enchanted_book', b, 4))
                atmxAnvilCheck(atmxAnvilStrength(regular.getSlot(2).getItem(), b) === 0, 'Stellar applied an exceptional pairing: ' + defenses[first] + '+' + defenses[second])
                atmxAnvilCheck(atmxAnvilStrength(exceptional.getSlot(2).getItem(), a) === 4
                    && atmxAnvilStrength(exceptional.getSlot(2).getItem(), b) === 4, 'Transcendent blocked an allowed pair: ' + defenses[first] + '+' + defenses[second])
            }
        }
        var density = registry.getHolder(AtmxAnvilId.parse('minecraft:density')).orElseThrow()
        var breach = registry.getHolder(AtmxAnvilId.parse('minecraft:breach')).orElseThrow()
        var regularMace = atmxAnvilMake(level, player, 4, atmxAnvilStock('minecraft:mace', density, 3),
            atmxAnvilStock('minecraft:enchanted_book', breach, 3))
        var exceptionalMace = atmxAnvilMake(level, player, 5, atmxAnvilStock('minecraft:mace', density, 3),
            atmxAnvilStock('minecraft:enchanted_book', breach, 3))
        atmxAnvilCheck(atmxAnvilStrength(regularMace.getSlot(2).getItem(), breach) === 0, 'Stellar allowed the exclusive mace pair')
        atmxAnvilCheck(atmxAnvilStrength(exceptionalMace.getSlot(2).getItem(), density) === 3
            && atmxAnvilStrength(exceptionalMace.getSlot(2).getItem(), breach) === 3, 'Transcendent blocked the allowed mace pair')
        console.info('ATMX_ANVIL_PAIR_SET six Protection pairs plus Density/Breach')

        var paid = atmxAnvilMake(level, player, 4, Item.of('minecraft:diamond_chestplate'),
            atmxAnvilStock('minecraft:enchanted_book', protection, 8))
        var cost = paid.getCost()
        var resultSlot = paid.getSlot(2)
        atmxAnvilCheck(cost > 39 && !resultSlot.mayPickup(player), 'Unaffordable operation was available or still capped')
        player.giveExperiencePoints(150000)
        var before = AtmxAnvilXp.getExperience(player)
        atmxAnvilCheck(resultSlot.mayPickup(player), 'A funded advanced anvil payment was rejected')
        resultSlot.onTake(player, resultSlot.remove(1))
        var spent = before - AtmxAnvilXp.getExperience(player)
        atmxAnvilCheck(spent === AtmxAnvilRule.totalPoints(cost), 'Unexpected native point debit: ' + spent + ' for ' + cost + ' levels')
        atmxAnvilCheck(paid.getSlot(0).getItem().isEmpty() && paid.getSlot(1).getItem().isEmpty(), 'Paid operation preserved its inputs')
        console.info('ATMX_ANVIL_PAID levels=' + cost + ' points=' + spent)
        console.info('ATMX_ANVIL_PASS: six tier boundaries, preserved item, exceptional pair and actual debit')
    } catch (error) {
        atmxAnvilRan = true
        console.error('ATMX_ANVIL_FAIL: ' + error)
    }
})