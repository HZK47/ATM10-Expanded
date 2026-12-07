// Test-only fixture. The stage runner copies this only to its disposable server.
const HnnRegistry = Java.loadClass('dev.shadowsoffire.hostilenetworks.data.DataModelRegistry')
const HnnModelItem = Java.loadClass('dev.shadowsoffire.hostilenetworks.item.DataModelItem')
const HnnModelInstance = Java.loadClass('dev.shadowsoffire.hostilenetworks.data.DataModelInstance')
const HnnEvents = Java.loadClass('dev.shadowsoffire.hostilenetworks.HostileEvents')
const HnnLearner = Java.loadClass('dev.shadowsoffire.hostilenetworks.item.DeepLearnerItem')
const McRegistries = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const McResource = Java.loadClass('net.minecraft.resources.ResourceLocation')
const McBlockPos = Java.loadClass('net.minecraft.core.BlockPos')

const fishCases = [
    { fish: 'salmon', count: 8, z: 1 },
    { fish: 'tropical_fish', count: 8, z: 2 },
    { fish: 'pufferfish', count: 4, z: 3 }
]
const supply = 64000
let phase = 'waiting'
let elapsed = 0

function requireFixture(condition, detail) {
    if (!condition) throw new Error(detail)
}

function itemId(stack) {
    return String(McRegistries.ITEM.getKey(stack.getItem()))
}

function machine(level, x, z) {
    return level.getBlockEntity(new McBlockPos(x, 200, z))
}

function requireFishOutput(fixture) {
    var inventory = fixture.fab.getInventory()
    var count = 0
    for (var slot = 1; slot < inventory.getSlots(); slot++) {
        var stack = inventory.getStackInSlot(slot)
        if (!stack.isEmpty()) {
            requireFixture(itemId(stack) === 'minecraft:' + fixture.fish, 'Unexpected fabricator output for ' + fixture.fish)
            count += stack.getCount()
        }
    }
    requireFixture(count === fixture.count, 'Wrong fabricator output count for ' + fixture.fish + ': ' + count)
    requireFixture(inventory.getStackInSlot(0).isEmpty(), 'Prediction was not consumed: ' + fixture.fish)
}

function reportCoverage(registry) {
    var types = McRegistries.ENTITY_TYPE.keySet().iterator()
    while (types.hasNext()) {
        var id = types.next()
        var type = McRegistries.ENTITY_TYPE.get(id)
        var models = registry.getForEntity(type).iterator()
        var modelIds = []
        while (models.hasNext()) modelIds.push(String(registry.getKey(models.next())))
        console.info('ATMX_HNN_COVERAGE ' + id + ' ' + type.getCategory().getName() + ' ' + (modelIds.join(',') || '-'))
    }
}

function prepareFish(registry, fixture) {
    var identity = 'atm10expanded:' + fixture.fish
    var model = registry.getValue(McResource.parse(identity))
    requireFixture(model != null, 'Missing registered model: ' + identity)
    var entityType = model.entity()
    var entityId = String(McRegistries.ENTITY_TYPE.getKey(entityType))
    requireFixture(entityId === 'minecraft:' + fixture.fish && registry.getForEntity(entityType).size() === 1, 'Wrong entity or competing model for ' + identity)
    requireFixture(model.simCost() === 64, 'Wrong simulation cost for ' + identity)
    requireFixture(itemId(model.baseDrop()) === 'hostilenetworks:overworld_prediction', 'Wrong base prediction for ' + identity)
    requireFixture(model.fabDrops().size() === 1 && itemId(model.fabDrops().get(0)) === entityId && model.fabDrops().get(0).getCount() === fixture.count, 'Invalid configured drop for ' + identity)

    var modelStack = Item.of('hostilenetworks:data_model')
    HnnModelItem.setStoredModel(modelStack, model)
    var learner = Item.of('hostilenetworks:deep_learner')
    var handler = HnnLearner.getItemHandler(learner)
    var initial = HnnModelItem.getData(modelStack)
    handler.setStackInSlot(0, modelStack)
    HnnEvents.updateModels(learner, McRegistries.ENTITY_TYPE.get(McResource.parse('minecraft:zombie')), 0)
    requireFixture(HnnModelItem.getData(handler.getStackInSlot(0)) === initial, 'Unrelated entity advanced the model')
    HnnEvents.updateModels(learner, entityType, 0)
    var trained = handler.getStackInSlot(0)
    requireFixture(HnnModelItem.getData(trained) > initial, 'Matching entity did not advance the model')
    console.info('ATMX_HNN_TRAINING ' + identity + ' ' + initial + ' ' + HnnModelItem.getData(trained))

    // Seed a mature, deterministic fixture for the machine test. This never ships with a release.
    HnnModelItem.setData(trained, 10000)
    var mature = new HnnModelInstance(trained, 0)
    requireFixture(mature.getAccuracy() === 1, 'Expected the baseline self-aware accuracy')
    var matrix = Item.of('hostilenetworks:prediction_matrix')
    requireFixture(model.input().test(matrix), 'Configured input rejected the Prediction Matrix')
    var inventory = fixture.chamber.getInventory()
    inventory.setStackInSlot(0, trained)
    inventory.setStackInSlot(1, matrix)
}

ServerEvents.tick(event => {
    if (phase === 'passed' || phase === 'failed') return
    try {
        var level = event.server.overworld()
        if (!level.isLoaded(new McBlockPos(2, 200, 1))) return
        if (phase === 'waiting') {
            for (var fixture of fishCases) {
                fixture.chamber = machine(level, 2, fixture.z)
                fixture.fab = machine(level, 3, fixture.z)
                if (fixture.chamber == null || fixture.fab == null) return
            }
            if (String(McRegistries.BLOCK.getKey(level.getBlockState(new McBlockPos(4, 200, 4)).getBlock())) === 'minecraft:emerald_block') {
                for (var fixture of fishCases) requireFishOutput(fixture)
                console.info('ATMX_HNN_RESTART_PASS: all three saved fabricator outputs verified')
                phase = 'passed'
                return
            }
            var registry = HnnRegistry.INSTANCE
            reportCoverage(registry)
            for (var fixture of fishCases) prepareFish(registry, fixture)
            phase = 'unpowered'
            return
        }
        elapsed++
        if (elapsed > 420) throw new Error('Native machines exceeded the bounded fixture duration at ' + phase)
        if (phase === 'unpowered' && elapsed >= 6) {
            for (var fixture of fishCases) {
                var inventory = fixture.chamber.getInventory()
                requireFixture(inventory.getStackInSlot(1).getCount() === 1 && inventory.getStackInSlot(3).isEmpty(), 'An unpowered chamber consumed input or produced output')
                requireFixture(fixture.chamber.getEnergy().receiveEnergy(supply, false) === supply, 'Could not supply chamber FE')
            }
            phase = 'infer'
        } else if (phase === 'infer') {
            if (fishCases.some(fixture => fixture.chamber.getInventory().getStackInSlot(3).isEmpty())) return
            for (var fixture of fishCases) {
                var inventory = fixture.chamber.getInventory()
                var prediction = inventory.extractItem(3, 1, false)
                var holder = HnnModelItem.getStoredModel(prediction)
                requireFixture(itemId(prediction) === 'hostilenetworks:prediction' && holder.isBound(), 'Missing model-bound prediction')
                requireFixture(String(HnnRegistry.INSTANCE.getKey(holder.get())) === 'atm10expanded:' + fixture.fish, 'Wrong prediction model')
                var base = inventory.getStackInSlot(2)
                requireFixture(itemId(base) === 'hostilenetworks:overworld_prediction' && base.getCount() === 1, 'Wrong base output')
                requireFixture(inventory.getStackInSlot(1).isEmpty() && inventory.getStackInSlot(3).isEmpty(), 'Expected one matrix and one prediction')
                fixture.chamberCost = supply - fixture.chamber.getEnergyStored()
                requireFixture(fixture.chamberCost > 0, 'Inference spent zero FE')
                fixture.fab.setFixedDrop(holder, 0)
                fixture.fab.getInventory().setStackInSlot(0, prediction)
                requireFixture(fixture.fab.getEnergy().receiveEnergy(supply, false) === supply, 'Could not supply fabricator FE')
            }
            phase = 'fabricate'
        } else if (phase === 'fabricate') {
            if (fishCases.some(fixture => !fixture.fab.getInventory().getStackInSlot(0).isEmpty())) return
            for (var fixture of fishCases) {
                requireFishOutput(fixture)
                var fabCost = supply - fixture.fab.getEnergyStored()
                requireFixture(fabCost > 0, 'Fabrication spent zero FE')
                console.info('ATMX_HNN_CYCLE ' + fixture.fish + ' inference_fe=' + fixture.chamberCost + ' fabrication_fe=' + fabCost + ' output=' + fixture.count)
            }
            console.info('ATMX_HNN_MACHINE_PASS: native inference and fabrication verified for all three fish')
            phase = 'passed'
        }
    } catch (error) {
        phase = 'failed'
        console.error('ATMX_HNN_FAIL: ' + error)
    }
})
