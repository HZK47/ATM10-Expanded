// Disposable witness for exact installed Mekanism activity and ticket footprint.
const AtmxTicketPos = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxTicketChunk = Java.loadClass('net.minecraft.world.level.ChunkPos')
const AtmxTicketRegistries = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const atmxChunkX = 64
const atmxChunkZ = 0
const atmxControllerPos = new AtmxTicketPos(atmxChunkX * 16, 200, atmxChunkZ * 16)
const atmxTicketMarker = new AtmxTicketPos(atmxChunkX * 16 + 1, 200, atmxChunkZ * 16)
let atmxTicketPhase = 'waiting'
let atmxTicketTicks = 0
let atmxTicketSelected = []
let atmxTicketIdleEligibility = false

function atmxTicketCheck(condition, detail) {
    if (!condition) throw new Error(detail)
}

function atmxTicketSnapshot(level) {
    var chunks = level.getChunkSource()
    var footprint = {resident: [], block: [], entities: []}
    for (var dX = -4; dX <= 4; dX++) {
        for (var dZ = -4; dZ <= 4; dZ++) {
            var x = atmxChunkX + dX
            var z = atmxChunkZ + dZ
            var key = String(dX) + ',' + String(dZ)
            if (chunks.getChunkNow(x, z) != null) footprint.resident.push(key)
            var position = new AtmxTicketPos(x * 16, 200, z * 16)
            if (level.shouldTickBlocksAt(position)) footprint.block.push(key)
            if (level.isPositionEntityTicking(position)) footprint.entities.push(key)
        }
    }
    return footprint
}

ServerEvents.tick(event => {
    if (atmxTicketPhase === 'passed' || atmxTicketPhase === 'failed') return
    try {
        var level = event.server.overworld()
        var source = level.getChunkSource()
        var center = AtmxTicketChunk.asLong(atmxChunkX, atmxChunkZ)
        if (atmxTicketPhase === 'waiting') {
            if (source.getChunkNow(atmxChunkX, atmxChunkZ) == null) return
            var id = String(AtmxTicketRegistries.BLOCK.getKey(level.getBlockState(atmxTicketMarker).getBlock()))
            if (id !== 'minecraft:gold_block') return
            atmxTicketCheck(level.getForcedChunks().contains(center), 'Temporary fixture bootstrap ticket was not visible')
            var initial = level.getBlockEntity(atmxControllerPos)
            atmxTicketCheck(initial != null && initial.getChunkSet().size() === 1, 'Unexpected native default chunk selection')
            var layoutMarker = new AtmxTicketPos(atmxChunkX * 16 + 2, 200, atmxChunkZ * 16)
            var layout = String(AtmxTicketRegistries.BLOCK.getKey(level.getBlockState(layoutMarker).getBlock()))
            var selectSquare = layout === 'minecraft:emerald_block'
            for (var dX = -2; dX <= 2; dX++) {
                for (var dZ = -2; dZ <= 2; dZ++) {
                    if (!selectSquare && (dZ !== 0 || dX < 0 || dX > 1)) continue
                    if (dX !== 0 || dZ !== 0) initial.toggleChunkLoadingAt(dX + 2, dZ + 2)
                    atmxTicketSelected.push(String(dX) + ',' + String(dZ))
                }
            }
            atmxTicketCheck(initial.getChunkSet().size() === atmxTicketSelected.length, 'Unexpected native selection count')
            atmxTicketPhase = 'supply'
        }

        if (atmxTicketPhase === 'supply' || atmxTicketPhase === 'remote') {
            var tile = level.getBlockEntity(atmxControllerPos)
            atmxTicketCheck(tile != null, 'Powered controller was no longer loaded')
            var energy = tile.getEnergyContainer()
            if (energy.getMaxEnergy() < energy.getEnergyPerTick()) {
                console.info('ATMX_TICKET_CAPACITY ' + JSON.stringify({
                    selected: tile.getChunkSet().size(), capacity: energy.getMaxEnergy(),
                    requiredPerTick: energy.getEnergyPerTick(), available: energy.getEnergy()
                }))
                atmxTicketPhase = 'failed'
                return
            }
            var debit = energy.getMaxEnergy() - energy.getEnergy()
            energy.setEnergy(energy.getMaxEnergy())
            atmxTicketTicks++
            if (atmxTicketPhase === 'supply' && tile.getActive() && debit > 0) {
                console.info('ATMX_TICKET_BOOTSTRAP_READY nativeDebit=' + debit)
                atmxTicketPhase = 'remote'
                atmxTicketTicks = 0
            } else if (atmxTicketPhase === 'remote' && !level.getForcedChunks().contains(center)) {
                var sampled = atmxTicketSnapshot(level)
                if (atmxTicketSelected.every(key => sampled.entities.includes(key)) && tile.getActive() && debit > 0) {
                    console.info('ATMX_TICKET_POWERED ' + JSON.stringify({selected: tile.getChunkSet().size(), nativeDebit: debit, footprint: sampled}))
                    energy.setEnergy(0)
                    atmxTicketPhase = 'depleted'
                    atmxTicketTicks = 0
                }
            }
            if (atmxTicketTicks > 240) throw new Error('Mekanism ticket test did not reach independent powered activity')
        } else if (atmxTicketPhase === 'depleted') {
            atmxTicketTicks++
            var unloaded = atmxTicketSnapshot(level)
            if (!atmxTicketIdleEligibility && unloaded.block.length === 0 && unloaded.entities.length === 0) {
                atmxTicketIdleEligibility = true
                console.info('ATMX_TICKET_DEPLETED ' + JSON.stringify(unloaded))
            }
            if (atmxTicketIdleEligibility && unloaded.resident.length === 0) {
                console.info('ATMX_TICKET_RELEASED ' + JSON.stringify({ticks: atmxTicketTicks, footprint: unloaded}))
                console.info('ATMX_TICKET_PASS: native footprint fully released after depletion')
                atmxTicketPhase = 'passed'
            } else if (atmxTicketTicks > 240) {
                throw new Error('Artificial native footprint persisted after power loss: ' + JSON.stringify(unloaded))
            }
        }
    } catch (error) {
        atmxTicketPhase = 'failed'
        console.error('ATMX_TICKET_FAIL: ' + error)
    }
})