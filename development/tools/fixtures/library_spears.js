// Disposable native witness for the installed libraries and the pinned spear candidate.
const AtmxLibraryLookup = Java.loadClass('net.minecraft.core.registries.Registries')
const AtmxLibraryResource = Java.loadClass('net.minecraft.resources.ResourceLocation')
const AtmxLibraryPos = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxLibraryRegistries = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const AtmxLibraryHelper = Java.loadClass('net.minecraft.world.item.enchantment.EnchantmentHelper')
const AtmxLibraryTile = Java.loadClass('dev.shadowsoffire.apothic_enchanting.library.EnchLibraryTile')
const AtmxLibraryApoth = Java.loadClass('dev.shadowsoffire.apothic_enchanting.ApothicEnchanting')
const AtmxLibraryDirections = Java.loadClass('net.minecraft.core.Direction')
const AtmxSpear = Java.loadClass('com.notunanancyowen.spears.Spears')
let atmxLibraryRan = false

function atmxLibraryCheck(condition, detail) {
    if (!condition) throw new Error(detail)
}

function atmxLibraryBook(enchantment, strength) {
    var stack = Item.of('minecraft:enchanted_book')
    AtmxLibraryHelper.updateEnchantments(stack, mutable => mutable.set(enchantment, strength))
    return stack
}

function atmxLibraryTest(tile, enchantment, maximum, kind, restart) {
    var points = tile.getPointsMap()
    var levels = tile.getLevelsMap()
    atmxLibraryCheck(tile.getEnchantmentCap(enchantment) === maximum, 'Unexpected effective cap on ' + kind)
    if (restart) {
        atmxLibraryCheck(points.getInt(enchantment) === 8 && levels.getInt(enchantment) === 3, 'Library values did not persist: ' + kind)
        atmxLibraryCheck(tile.canExtract(enchantment, 3, 0), 'Learned extraction unavailable after restart: ' + kind)
        console.info('ATMX_LIBRARY_RESTART ' + kind + ' 8 3')
        return
    }
    var input = tile.getItemHandler(AtmxLibraryDirections.UP)
    var probe = atmxLibraryBook(enchantment, 1)
    atmxLibraryCheck(input.insertItem(0, probe, true).isEmpty() && points.getInt(enchantment) === 0, 'Simulated deposit mutated the library')
    for (var index = 0; index < 8; index++) {
        atmxLibraryCheck(input.insertItem(0, atmxLibraryBook(enchantment, 1), false).isEmpty(), 'Library rejected a valid book')
    }
    atmxLibraryCheck(points.getInt(enchantment) === 8 && levels.getInt(enchantment) === 1, 'Wrong points or knowledge after eight level-I books')
    var requested = Item.of('minecraft:enchanted_book')
    atmxLibraryCheck(!tile.canExtract(enchantment, 3, 0), 'Low-level books granted undiscovered level III')
    tile.extractEnchant(requested, enchantment, 3)
    atmxLibraryCheck(points.getInt(enchantment) === 8, 'Rejected extraction spent points')
    atmxLibraryCheck(AtmxLibraryHelper.getEnchantmentsForCrafting(requested).getLevel(enchantment) === 0, 'Rejected extraction changed the book')
    atmxLibraryCheck(input.insertItem(0, atmxLibraryBook(enchantment, 3), false).isEmpty(), 'Library rejected the level-III witness')
    atmxLibraryCheck(points.getInt(enchantment) === 12 && levels.getInt(enchantment) === 3, 'Book did not authorize its exact level')
    tile.extractEnchant(requested, enchantment, 3)
    atmxLibraryCheck(points.getInt(enchantment) === 8, 'Extraction did not pay its four points')
    atmxLibraryCheck(AtmxLibraryHelper.getEnchantmentsForCrafting(requested).getLevel(enchantment) === 3, 'Output lacks the authorized enchantment')
    console.info('ATMX_LIBRARY_CYCLE ' + kind + ' 8 3 cap=' + maximum)
}

function atmxSpearTest(server, lookup) {
    var materials = ['wooden', 'stone', 'iron', 'golden', 'diamond', 'netherite']
    if (AtmxLibraryRegistries.ITEM.containsKey(AtmxLibraryResource.parse('minecraft:copper_spear'))) {
        materials.push('copper')
    } else {
        atmxLibraryCheck(!server.getRecipeManager().byKey(AtmxLibraryResource.parse('minecraft:copper_spear')).isPresent(), 'Copper recipe exists without its output')
        console.info('ATMX_SPEAR_OPTIONAL copper unavailable')
    }
    for (var name of materials) {
        var itemId = 'minecraft:' + name + '_spear'
        var stack = Item.of(itemId)
        atmxLibraryCheck(!stack.isEmpty() && stack.isDamageableItem(), 'Missing functional spear ' + itemId)
        var reach = stack.get(AtmxSpear.ATTACK_RANGE)
        var charge = stack.get(AtmxSpear.KINETIC_WEAPON)
        var thrust = stack.get(AtmxSpear.PIERCING_WEAPON)
        atmxLibraryCheck(reach != null && reach.maxReach() > reach.minReach(), 'Invalid reach component ' + itemId)
        atmxLibraryCheck(charge != null && charge.getUseTicks() > 0 && thrust != null, 'Charge or thrust component unavailable ' + itemId)
        var recipeId = AtmxLibraryResource.parse(itemId + (name === 'netherite' ? '_smithing' : ''))
        var recipe = server.getRecipeManager().byKey(recipeId).orElseThrow().value()
        var result = recipe.getResultItem(server.registryAccess())
        atmxLibraryCheck(String(AtmxLibraryRegistries.ITEM.getKey(result.getItem())) === itemId, 'Spear recipe has a different output ' + itemId)
        console.info('ATMX_SPEAR_ITEM ' + itemId + ' maxReach=' + reach.maxReach() + ' chargeUseTicks=' + charge.getUseTicks())
    }
    var lunge = lookup.getHolder(AtmxLibraryResource.parse('minecraft:lunge')).orElseThrow().value()
    atmxLibraryCheck(lunge.isSupportedItem(Item.of('minecraft:iron_spear')), 'Lunge rejected an iron spear')
    atmxLibraryCheck(!lunge.isSupportedItem(Item.of('minecraft:iron_sword')), 'Lunge unexpectedly supports an iron sword')
}

ServerEvents.tick(event => {
    if (atmxLibraryRan) return
    try {
        var server = event.server
        var world = server.overworld()
        var first = new AtmxLibraryPos(1, 200, 1)
        var second = new AtmxLibraryPos(1, 200, 2)
        var marker = new AtmxLibraryPos(1, 200, 3)
        if (!world.isLoaded(marker)) return
        var markerId = String(AtmxLibraryRegistries.BLOCK.getKey(world.getBlockState(marker).getBlock()))
        if (markerId !== 'minecraft:gold_block' && markerId !== 'minecraft:emerald_block') return
        atmxLibraryRan = true
        var basic = world.getBlockEntity(first)
        var alexandria = world.getBlockEntity(second)
        atmxLibraryCheck(basic != null && alexandria != null, 'The native library blocks did not create their block entities')
        var lookup = server.registryAccess().registryOrThrow(AtmxLibraryLookup.ENCHANTMENT)
        var protection = lookup.getHolder(AtmxLibraryResource.parse('minecraft:protection')).orElseThrow()
        var configured = AtmxLibraryApoth.getEnchInfo(protection).getMaxLevel()
        atmxLibraryCheck(configured >= 3, 'Unexpected Protection config maximum')
        atmxLibraryCheck(AtmxLibraryTile.levelToPoints(20) === 524288, 'Unexpected level-XX point conversion')
        var restart = markerId === 'minecraft:emerald_block'
        atmxLibraryTest(basic, protection, Math.min(16, configured), 'library', restart)
        atmxLibraryTest(alexandria, protection, Math.min(31, configured), 'ender_library', restart)
        if (!restart) atmxSpearTest(server, lookup)
        console.info('ATMX_LIBRARY_SPEARS_PASS ' + (restart ? 'restart' : 'first-boot'))
    } catch (error) {
        atmxLibraryRan = true
        console.error('ATMX_LIBRARY_SPEARS_FAIL: ' + error)
    }
})