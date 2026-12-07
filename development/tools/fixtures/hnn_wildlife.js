// Isolated native discovery checks and paid HNN production. No client account is used.
const WildlifeRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const WildlifeId = Java.loadClass('net.minecraft.resources.ResourceLocation')
const WildlifePos = Java.loadClass('net.minecraft.core.BlockPos')
const WildlifeTag = Java.loadClass('net.minecraft.nbt.CompoundTag')
const WildlifeSpawn = Java.loadClass('net.minecraft.world.entity.MobSpawnType')
const WildlifeGuard = Java.loadClass('atm10expanded.hnn.WildlifeAttunement')
const WildlifeModels = Java.loadClass('dev.shadowsoffire.hostilenetworks.data.DataModelRegistry')
const WildlifeItem = Java.loadClass('dev.shadowsoffire.hostilenetworks.item.DataModelItem')
const WildlifeFake = Java.loadClass('net.neoforged.neoforge.common.util.FakePlayerFactory')
const WildlifeBus = Java.loadClass('net.neoforged.neoforge.common.NeoForge')
const WildlifeInteract = Java.loadClass('net.neoforged.neoforge.event.entity.player.PlayerInteractEvent$EntityInteractSpecific')
const WildlifeHand = Java.loadClass('net.minecraft.world.InteractionHand')
const WildlifeResult = Java.loadClass('net.minecraft.world.InteractionResult')
const WildlifeVec = Java.loadClass('net.minecraft.world.phys.Vec3')

const wildlifeCases = [
    ['angler_fish', 'deeperdarker:angler_fish', 'deeperdarker:angler_fish', 4, 0],
    ['lionfish', 'cataclysm:lionfish', 'cataclysm:lionfish', 4, 0],
    ['rookfish', 'eternal_starlight:rookfish', 'eternal_starlight:rookfish', 4, 0],
    ['rookfish', 'eternal_starlight:rookfish', 'eternal_starlight:rookfish_air_sac', 2, 1],
    ['shadow_snail', 'eternal_starlight:shadow_snail', 'eternal_starlight:shadow_snail_meat', 4, 0],
    ['shadow_snail', 'eternal_starlight:shadow_snail', 'eternal_starlight:shadow_snail_shell', 2, 1]
].map((row, i) => ({ model: row[0], type: row[1], drop: row[2], count: row[3], selection: row[4], z: i + 1 }))
const wildlifePower = 64000
const wildlifeMarker = new WildlifePos(4, 200, 4)
let wildlifePhase = 'setup'
let wildlifeTicks = 0

function requireWildlife(condition, reason) {
    if (!condition) throw new Error(reason)
}

function wildlifeItemId(stack) {
    return String(WildlifeRegistry.ITEM.getKey(stack.getItem()))
}

function wildlifeDiscovery(level, type, subject) {
    var natural = type.create(level)
    var artificial = type.create(level)
    var restored = type.create(level)
    var difficulty = level.getCurrentDifficultyAt(wildlifeMarker)
    natural.finalizeSpawn(level, difficulty, WildlifeSpawn.NATURAL, null)
    artificial.finalizeSpawn(level, difficulty, WildlifeSpawn.COMMAND, null)
    requireWildlife(WildlifeGuard.isNaturalSpecimen(natural), 'Natural provenance rejected for ' + subject)
    requireWildlife(!WildlifeGuard.isNaturalSpecimen(artificial), 'Command provenance accepted for ' + subject)
    requireWildlife(!WildlifeGuard.isNaturalSpecimen(restored), 'Unknown provenance accepted for ' + subject)
    restored.load(natural.saveWithoutId(new WildlifeTag()))
    requireWildlife(WildlifeGuard.isNaturalSpecimen(restored), 'Natural provenance lost on NBT round trip for ' + subject)

    // Post the normal high-priority event with NeoForge's own non-account actor.
    var actor = WildlifeFake.getMinecraft(level)
    var blank = 'hostilenetworks:blank_data_model'
    actor.setItemInHand(WildlifeHand.MAIN_HAND, Item.of(blank))
    var interact = new WildlifeInteract(actor, WildlifeHand.MAIN_HAND, natural, WildlifeVec.ZERO)
    WildlifeBus.EVENT_BUS.post(interact)
    requireWildlife(interact.isCanceled() && interact.getCancellationResult() === WildlifeResult.FAIL,
                    'Fake player interaction reached native attunement for ' + subject)
    requireWildlife(wildlifeItemId(actor.getItemInHand(WildlifeHand.MAIN_HAND)) === blank,
                    'Denied fake player lost the blank model for ' + subject)
    console.info('ATMX_WILDLIFE_DISCOVERY ' + subject + ' natural=true command=false unknown=false restore=true fake=false')
}

function setupWildlife(level, row) {
    var modelId = 'atm10expanded:wildlife/' + row.model
    var registry = WildlifeModels.INSTANCE
    var model = registry.getValue(WildlifeId.parse(modelId))
    requireWildlife(model !== null, 'Missing model ' + modelId)
    var type = model.entity()
    requireWildlife(String(WildlifeRegistry.ENTITY_TYPE.getKey(type)) === row.type && registry.getForEntity(type).size() === 1,
                    'Entity or model conflict for ' + modelId)
    var drop = model.fabDrops().get(row.selection)
    requireWildlife(wildlifeItemId(drop) === row.drop && drop.getCount() === row.count && model.simCost() === 64,
                    'Registered reward or tariff differs for ' + modelId)
    if (row.selection === 0) wildlifeDiscovery(level, type, row.type)
    var modelStack = Item.of('hostilenetworks:data_model')
    WildlifeItem.setStoredModel(modelStack, model)
    // Seed native maturity only for the isolated deterministic output check.
    WildlifeItem.setData(modelStack, 10000)
    row.chamber.getInventory().setStackInSlot(0, modelStack)
    row.chamber.getInventory().setStackInSlot(1, Item.of('hostilenetworks:prediction_matrix'))
}

function wildlifeOutput(row) {
    var inventory = row.fab.getInventory()
    var count = 0
    requireWildlife(inventory.getStackInSlot(0).isEmpty(), 'Fabricator did not consume prediction for ' + row.drop)
    for (var slot = 1; slot < inventory.getSlots(); slot++) {
        var stack = inventory.getStackInSlot(slot)
        if (stack.isEmpty()) continue
        requireWildlife(wildlifeItemId(stack) === row.drop, 'Unexpected fabricator output for ' + row.drop)
        count += stack.getCount()
    }
    requireWildlife(count === row.count, 'Unexpected fabricator count for ' + row.drop)
}

ServerEvents.tick(event => {
    if (wildlifePhase === 'done') return
    try {
        var level = event.server.overworld()
        if (!level.isLoaded(wildlifeMarker)) return
        if (wildlifePhase === 'setup') {
            for (var row of wildlifeCases) {
                row.chamber = level.getBlockEntity(new WildlifePos(2, 200, row.z))
                row.fab = level.getBlockEntity(new WildlifePos(3, 200, row.z))
                if (row.chamber === null || row.fab === null) return
            }
            if (String(WildlifeRegistry.BLOCK.getKey(level.getBlockState(wildlifeMarker).getBlock())) === 'minecraft:diamond_block') {
                for (var row of wildlifeCases) wildlifeOutput(row)
                console.info('ATMX_WILDLIFE_RESTART all six native output slots persisted')
                wildlifePhase = 'done'
                return
            }
            for (var row of wildlifeCases) setupWildlife(level, row)
            wildlifePhase = 'unpowered'
            return
        }
        if (++wildlifeTicks > 450) throw new Error('Fixture exceeded 450 ticks in ' + wildlifePhase)
        if (wildlifePhase === 'unpowered' && wildlifeTicks >= 8) {
            for (var row of wildlifeCases) {
                var inventory = row.chamber.getInventory()
                requireWildlife(inventory.getStackInSlot(1).getCount() === 1 && inventory.getStackInSlot(3).isEmpty(),
                                'Unpowered chamber changed state for ' + row.drop)
                requireWildlife(row.chamber.getEnergy().receiveEnergy(wildlifePower, false) === wildlifePower, 'Chamber power supply failed')
            }
            wildlifePhase = 'infer'
        } else if (wildlifePhase === 'infer') {
            if (wildlifeCases.some(row => row.chamber.getInventory().getStackInSlot(3).isEmpty())) return
            for (var row of wildlifeCases) {
                var inventory = row.chamber.getInventory()
                var prediction = inventory.extractItem(3, 1, false)
                var holder = WildlifeItem.getStoredModel(prediction)
                requireWildlife(holder.isBound() && String(WildlifeModels.INSTANCE.getKey(holder.get())) === 'atm10expanded:wildlife/' + row.model,
                                'Wrong model bound to prediction for ' + row.drop)
                requireWildlife(wildlifeItemId(inventory.getStackInSlot(2)) === 'hostilenetworks:overworld_prediction' &&
                                inventory.getStackInSlot(2).getCount() === 1 && inventory.getStackInSlot(1).isEmpty(),
                                'Simulation input or output count differs for ' + row.drop)
                row.inferenceFe = wildlifePower - row.chamber.getEnergyStored()
                row.fab.setFixedDrop(holder, row.selection)
                row.fab.getInventory().setStackInSlot(0, prediction)
                requireWildlife(row.fab.getEnergy().receiveEnergy(wildlifePower, false) === wildlifePower, 'Fabricator power supply failed')
            }
            wildlifePhase = 'fabricate'
        } else if (wildlifePhase === 'fabricate') {
            if (wildlifeCases.some(row => !row.fab.getInventory().getStackInSlot(0).isEmpty())) return
            for (var row of wildlifeCases) {
                wildlifeOutput(row)
                var fabricated = wildlifePower - row.fab.getEnergyStored()
                requireWildlife(row.inferenceFe > 0 && fabricated > 0, 'No native FE charge for ' + row.drop)
                console.info('ATMX_WILDLIFE_OUTPUT ' + row.drop + ' ' + row.count + ' ' + row.inferenceFe + ' ' + fabricated)
            }
            console.info('ATMX_WILDLIFE_PASS four models and six native reward selections passed')
            wildlifePhase = 'done'
        }
    } catch (error) {
        wildlifePhase = 'done'
        console.error('ATMX_WILDLIFE_FAIL ' + error)
    }
})