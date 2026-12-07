// Smoke-test a stock HNN Data Center in a fresh world. Models are seeded only in this fixture.
const CenterPos = Java.loadClass('net.minecraft.core.BlockPos')
const CenterId = Java.loadClass('net.minecraft.resources.ResourceLocation')
const CenterRegistries = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const CenterModels = Java.loadClass('dev.shadowsoffire.hostilenetworks.data.DataModelRegistry')
const CenterEmpty = Java.loadClass('net.minecraft.world.item.ItemStack')
const CenterStack = Java.loadClass('dev.shadowsoffire.hostilenetworks.item.DataModelItem')
const CenterTile = Java.loadClass('dev.shadowsoffire.hostilenetworks.tile.DataCenterTileEntity')
const CenterSaved = Java.loadClass('net.minecraft.world.level.ForcedChunksSavedData')


const centerPos = new CenterPos(16, 201, 0)
const centerHole = new CenterPos(13, 202, 0)
const centerMigration = new CenterPos(20, 201, 8)
const centerSupply = 1000000
let centerPhase = 'setup'
let centerTicks = 0
let centerFabrication = 0

function centerAssert(predicate, description) {
    if (!predicate) throw new Error(description)
}

function centerTickets(level) {
    var data = level.getDataStorage().get(CenterSaved.factory(), CenterSaved.FILE_ID)
    if (data === null) return { nonTicking: 0, ticking: 0 }
    var tracker = data.getBlockForcedChunks()
    var ordinary = 0
    var active = 0
    var leased = tracker.getChunks().values().iterator()
    var ticking = tracker.getTickingChunks().values().iterator()
    while (leased.hasNext()) ordinary += leased.next().size()
    while (ticking.hasNext()) active += ticking.next().size()
    return { nonTicking: ordinary, ticking: active }
}

function centerOutput(inventory, item) {
    var count = 0
    for (var slot = CenterTile.OUTPUT_START; slot < CenterTile.TOTAL_SLOTS; slot++) {
        var stack = inventory.getStackInSlot(slot)
        if (!stack.isEmpty() && String(CenterRegistries.ITEM.getKey(stack.getItem())) === item) count += stack.getCount()
    }
    return count
}

function changeCenterPhase(phase) {
    centerPhase = phase
    centerTicks = 0
}

ServerEvents.tick(event => {
    if (centerPhase === 'done') return
    try {
        var level = event.server.overworld()
        if (!level.isLoaded(centerPos) || !level.isLoaded(centerHole)) return
        var machine = level.getBlockEntity(centerPos)
        if (machine === null) return
        var inventory = machine.getInventory()
        if (++centerTicks > 500) throw new Error('Native Data Center timeout during ' + centerPhase)
        if (centerPhase === 'setup') {
            var marker = String(CenterRegistries.BLOCK.getKey(level.getBlockState(centerMigration).getBlock()))
            if (marker === 'minecraft:diamond_block') {
                if (!machine.isShellValid()) return
                var tickets = centerTickets(level)

                centerAssert(tickets.nonTicking === 0 && tickets.ticking === 0, 'The saved legacy ticket was reinstated')
                var preservedModels = 0
                for (var slot = 0; slot < CenterTile.MODEL_SLOTS; slot++) {
                    var holder = CenterStack.getStoredModel(inventory.getStackInSlot(slot))
                    if (holder.isBound() && String(CenterModels.INSTANCE.getKey(holder.get())) === 'hostilenetworks:cow') {
                        preservedModels++
                    }
                }
                var existing = { models: preservedModels, beef: centerOutput(inventory, 'minecraft:beef'),
                                 base: centerOutput(inventory, 'hostilenetworks:overworld_prediction'),
                                 energy: machine.getEnergyStored(), tickets: tickets }
                centerAssert(existing.models === 25 && existing.beef === 800 && existing.base === 25 &&
                             existing.energy === 280000 && inventory.getStackInSlot(CenterTile.INPUT_START).isEmpty(),
                             'Legacy saved inventory or FE changed')
                console.info('ATMX_CENTER_MIGRATED ' + JSON.stringify(existing))
                inventory.setStackInSlot(CenterTile.INPUT_START, Item.of('hostilenetworks:prediction_matrix'))
                changeCenterPhase('upgrade')
                return
            }
            centerAssert(CenterTile.MODEL_SLOTS === 25 && CenterTile.INPUT_SLOTS === 4 && CenterTile.OUTPUT_SLOTS === 16,
                         'The installed stock slot layout differs')
            var recipes = event.server.getRecipeManager()
            for (var recipe of ['hostilenetworks:data_center', 'hostilenetworks:data_center_io_port']) {
                centerAssert(recipes.byKey(CenterId.parse(recipe)).isPresent(), 'Missing recipe ' + recipe)
            }
            var models = CenterModels.INSTANCE
            var cow = models.getValue(CenterId.parse('hostilenetworks:cow'))
            var grown = Item.of('hostilenetworks:data_model')
            CenterStack.setStoredModel(grown, cow)
            CenterStack.setData(grown, 10000)
            for (var slot = 0; slot < CenterTile.MODEL_SLOTS; slot++) inventory.setStackInSlot(slot, grown.copy())
            inventory.setStackInSlot(CenterTile.INPUT_START, Item.of('hostilenetworks:prediction_matrix', 25))
            machine.setFixedDrop(CenterStack.getStoredModel(grown), 0)
            centerFabrication = cow.fabDrops().get(0).getCount() * 25
            centerAssert(!machine.isShellValid() && centerTickets(level).nonTicking === 0, 'The incomplete shell acquired native tickets')
            console.info('ATMX_CENTER_EXPECT_SHELL')
            changeCenterPhase('unpowered')
        } else if (centerPhase === 'unpowered') {
            if (!machine.isShellValid()) return
            var ticket = centerTickets(level)
            centerAssert(machine.getEnergyStored() === 0 && inventory.getStackInSlot(CenterTile.INPUT_START).getCount() === 25,
                         'The valid unpowered machine consumed a matrix')
            console.info('ATMX_CENTER_UNPOWERED ' + JSON.stringify(ticket))
            for (var slot = CenterTile.OUTPUT_START; slot < CenterTile.TOTAL_SLOTS; slot++) {
                inventory.setStackInSlot(slot, Item.of('minecraft:cobblestone', 64))
            }
            centerAssert(machine.getEnergy().receiveEnergy(centerSupply, false) === centerSupply, 'Cannot supply stock Data Center FE')
            changeCenterPhase('full')
        } else if (centerPhase === 'full' && centerTicks >= 8) {
            centerAssert(machine.getEnergyStored() === centerSupply && inventory.getStackInSlot(CenterTile.INPUT_START).getCount() === 25,
                         'A saturated native Data Center consumed input or FE')
            console.info('ATMX_CENTER_BACKPRESSURE matrices=25 energy=' + centerSupply)
            for (var slot = CenterTile.OUTPUT_START; slot < CenterTile.TOTAL_SLOTS; slot++) {
                inventory.setStackInSlot(slot, CenterEmpty.EMPTY)
            }
            changeCenterPhase('production')
        } else if (centerPhase === 'production') {
            if (centerTicks === 8) {
                var active = machine.getActiveSlotsMask()
                centerAssert(active === 33554431, 'The native Data Center did not schedule 25 models')
                console.info('ATMX_CENTER_ACTIVE mask=' + active)
            }
            if (centerOutput(inventory, 'minecraft:beef') !== centerFabrication) return
            var base = centerOutput(inventory, 'hostilenetworks:overworld_prediction')
            var cost = centerSupply - machine.getEnergyStored()
            centerAssert(inventory.getStackInSlot(CenterTile.INPUT_START).isEmpty() && base === 25 && cost > 0,
                         'Native batch input, base output, or FE did not balance')
            console.info('ATMX_CENTER_PRODUCTION ' + JSON.stringify({ models: 25, beef: centerFabrication, base: base, consumedFe: cost }))
            changeCenterPhase('release')
        } else if (centerPhase === 'upgrade') {
            var beef = centerOutput(inventory, 'minecraft:beef')
            if (beef !== 832) return
            var resumed = { beef: beef, base: centerOutput(inventory, 'hostilenetworks:overworld_prediction'),
                            energy: machine.getEnergyStored() }
            centerAssert(resumed.base === 26 && resumed.energy === 251200 &&
                         inventory.getStackInSlot(CenterTile.INPUT_START).isEmpty(), 'The saved selection or finite FE accounting changed')
            console.info('ATMX_CENTER_RESUMED ' + JSON.stringify(resumed))
            centerPhase = 'done'
        } else if (centerPhase === 'release' && !machine.isShellValid()) {
            var ticket = centerTickets(level)
            centerAssert(ticket.nonTicking === 0 && ticket.ticking === 0, 'Invalid shell retained a native ticket')
            console.info('ATMX_CENTER_RELEASE ' + JSON.stringify(ticket))
            centerPhase = 'done'
        }
    } catch (error) {
        console.error('ATMX_CENTER_FAIL ' + error)
        centerPhase = 'done'
    }
})