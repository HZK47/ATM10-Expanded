// Exercise dormant-world admission against actual loaded holders and hopper transfers.
const AtmxGate = Java.loadClass('atm10expanded.activity.DimensionWakeGate')
const AtmxBudget = Java.loadClass('atm10expanded.activity.DimensionWakeGate$Budget')
const AtmxLease = Java.loadClass('atm10expanded.activity.NativeRegionLease')
const AtmxChunkPos = Java.loadClass('net.minecraft.world.level.ChunkPos')
const AtmxBlockPos = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const AtmxList = Java.loadClass('java.util.ArrayList')
const AtmxSet = Java.loadClass('java.util.HashSet')
const AtmxItems = Java.loadClass('net.minecraft.world.item.Items')
const AtmxStack = Java.loadClass('net.minecraft.world.item.ItemStack')
const AtmxTeams = Java.loadClass('dev.ftb.mods.ftbteams.api.FTBTeamsAPI')
const AtmxClaims = Java.loadClass('dev.ftb.mods.ftbchunks.api.FTBChunksAPI')
const AtmxColor = Java.loadClass('dev.ftb.mods.ftblibrary.icon.Color4I')
const AtmxDimPos = Java.loadClass('dev.ftb.mods.ftblibrary.math.ChunkDimPos')
const atmxMain = new AtmxChunkPos(96, 0)
const atmxOther = new AtmxChunkPos(104, 0)
const atmxPending = new AtmxChunkPos(120, 0)
const atmxMainPos = new AtmxBlockPos(1536, 200, 0)
const atmxOtherPos = new AtmxBlockPos(1664, 200, 0)
const atmxMarker = new AtmxBlockPos(1538, 200, 1)
const atmxScan = new AtmxBudget(1, 40, 9, 40, 9)
const atmxStrict = new AtmxBudget(4096, 40, 0, 0, 0)
const atmxLoose = new AtmxBudget(4096, 40, 9, 40, 9)
let atmxFirstLease = null
let atmxOtherLease = null
let atmxFirstSelection = null
let atmxOtherSelection = null
let atmxPrimary = null
let atmxEntity = null
let atmxProjected = null
let atmxTeams = null
let atmxHopper = null
let atmxHopperOther = null
let atmxPhase = 'setup'
let atmxTicks = 0
let atmxBeforeNoRenewal = 0

function atmxRequire(condition, detail) {
    if (!condition) throw new Error(detail)
}

function atmxSample(level, expected, marker) {
    var receipt = AtmxGate.lastReceipt(level)
    atmxRequire(receipt !== null && String(receipt.result()) === expected,
                'Expected ' + expected + ', got ' + receipt)
    console.info(marker + ' ' + JSON.stringify({
        result: String(receipt.result()), scanned: receipt.scanned(), blocks: receipt.block(),
        entities: receipt.entity(), incidentalBlocks: receipt.incidentalBlock(),
        incidentalEntities: receipt.incidentalEntity(), pressure: String(receipt.pressure())
    }))
    return receipt
}

function atmxAsk(level, budget) {
    AtmxGate.requestNextTick(level, atmxPrimary, new AtmxSet(), atmxTeams, budget)
}

ServerEvents.tick(event => {
    if (atmxPhase === 'done' || atmxPhase === 'failed') return
    try {
        var level = event.server.overworld()
        var chunks = level.getChunkSource()
        if (atmxPhase === 'setup') {
            if (chunks.getChunkNow(96, 0) === null) return
            var block = String(AtmxRegistry.BLOCK.getKey(level.getBlockState(atmxMarker).getBlock()))
            if (block !== 'minecraft:gold_block') return
            atmxHopper = level.getBlockEntity(atmxMainPos)
            atmxHopperOther = level.getBlockEntity(atmxOtherPos)
            atmxRequire(atmxHopper !== null && atmxHopperOther !== null, 'Expected two native test hoppers')
            atmxFirstLease = new AtmxLease(level, 1)
            atmxOtherLease = new AtmxLease(level, 1)
            atmxFirstSelection = new AtmxList()
            atmxOtherSelection = new AtmxList()
            atmxFirstSelection.add(atmxMain)
            atmxOtherSelection.add(atmxOther)
            atmxPrimary = new AtmxSet()
            atmxPrimary.add(atmxMain)
            atmxEntity = new AtmxSet()
            atmxEntity.add(atmxPending)
            atmxProjected = new AtmxSet()
            atmxProjected.add(atmxMain)
            atmxProjected.add(atmxPending)
            atmxTeams = new AtmxSet()
            var source = event.server.createCommandSourceStack()
            var team = AtmxTeams.api().getManager().createServerTeam(source, 'ATMXGateOwners', 'Disposable ownership', AtmxColor.WHITE)
            atmxTeams.add(team.getTeamId())
            atmxPhase = 'idle'
            console.info('ATMX_GATE_READY: two separate ordinary radius-one tickets')
        }
        if (atmxPhase !== 'release') atmxFirstLease.renew(atmxFirstSelection)
        if (atmxOtherLease !== null) atmxOtherLease.renew(atmxOtherSelection)
        if (atmxPhase === 'idle') {
            if (!level.getForcedChunks().isEmpty()) return
            if (++atmxTicks < 350) return
            atmxHopper.setItem(0, new AtmxStack(AtmxItems.COBBLESTONE, 64))
            atmxHopperOther.setItem(0, new AtmxStack(AtmxItems.COBBLESTONE, 64))
            atmxAsk(level, atmxScan)
            var rejected = false
            try {
                atmxAsk(level, atmxScan)
            } catch (error) {
                rejected = String(error).includes('one grant per tick')
            }
            atmxRequire(rejected, 'Duplicate grant in the same dimension and game tick was accepted')
            atmxPhase = 'scan'
        } else if (atmxPhase === 'scan') {
            var bounded = atmxSample(level, 'SCAN_LIMIT', 'ATMX_GATE_SCAN')
            atmxRequire(bounded.scanned() === 1, 'The scan reached beyond its inspection budget')
            atmxAsk(level, atmxStrict)
            atmxPhase = 'strict'
        } else if (atmxPhase === 'strict') {
            var strict = atmxSample(level, 'WORKLOAD_LIMIT', 'ATMX_GATE_STRICT')
            atmxRequire(strict.incidentalBlock() >= 1, 'Another live holder was missing from the footprint')
            var source = event.server.createCommandSourceStack()
            var foreign = AtmxTeams.api().getManager().createServerTeam(source, 'ATMXGateForeign', 'Foreign claim', AtmxColor.WHITE)
            var claim = AtmxClaims.api().getManager().getOrCreateData(foreign).claim(source, new AtmxDimPos(level, atmxOtherPos), false)
            atmxRequire(claim.isSuccess(), 'The foreign FTB claim could not be assigned')
            atmxAsk(level, atmxLoose)
            atmxPhase = 'foreign'
        } else if (atmxPhase === 'foreign') {
            atmxSample(level, 'FOREIGN_CLAIM', 'ATMX_GATE_FOREIGN')
            atmxRequire(atmxHopper.getItem(0).getCount() === 64 && atmxHopperOther.getItem(0).getCount() === 64,
                        'Rejected dimension grants advanced machinery')
            atmxOtherLease.close()
            atmxOtherLease = null
            atmxPhase = 'wait-unrelated'
            atmxTicks = 0
        } else if (atmxPhase === 'wait-unrelated') {
            atmxTicks++
            if (chunks.getChunkNow(104, 0) !== null || atmxTicks < 12) {
                if (atmxTicks > 100) throw new Error('Unrelated native holder did not unload')
                return
            }
            AtmxGate.requestNextTick(level, atmxProjected, atmxEntity, atmxTeams, atmxStrict)
            atmxPhase = 'projection'
        } else if (atmxPhase === 'projection') {
            var projected = atmxSample(level, 'WORKLOAD_LIMIT', 'ATMX_GATE_PROJECTED')
            atmxRequire(projected.entity() === 1 && chunks.getChunkNow(120, 0) === null,
                        'The projected entity cell escaped the workload cap or loaded before admission')
            atmxAsk(level, atmxStrict)
            atmxPhase = 'admitted'
        } else if (atmxPhase === 'admitted') {
            var admitted = atmxSample(level, 'ADMITTED', 'ATMX_GATE_ADMITTED')
            atmxRequire(admitted.incidentalBlock() === 0 && admitted.entity() === 0,
                        'Unexpected indirect workload in the paid cell admission')
            atmxAsk(level, atmxStrict)
            atmxPhase = 'advancing'
            atmxTicks = 1
        } else if (atmxPhase === 'advancing') {
            var hourly = AtmxGate.lastReceipt(level)
            atmxRequire(hourly !== null && String(hourly.result()) === 'ADMITTED', 'The repeated grant was lost')
            if (++atmxTicks < 40) {
                atmxAsk(level, atmxStrict)
            } else {
                atmxBeforeNoRenewal = atmxHopper.getItem(0).getCount()
                atmxRequire(atmxBeforeNoRenewal < 64, 'The authorized hopper did not actually transfer items')
                console.info('ATMX_GATE_ACTIVE ' + JSON.stringify({transferred: 64 - atmxBeforeNoRenewal, ticks: 40}))
                atmxPhase = 'unrenewed'
                atmxTicks = 0
            }
        } else if (atmxPhase === 'unrenewed') {
            if (++atmxTicks < 40) return
            var after = atmxHopper.getItem(0).getCount()
            atmxRequire(after === atmxBeforeNoRenewal, 'A one-tick grant renewed the native idle grace')
            console.info('ATMX_GATE_NO_GRACE ' + JSON.stringify({transferred: atmxBeforeNoRenewal - after, ticks: 40}))
            atmxFirstLease.close()
            atmxPhase = 'release'
            atmxTicks = 0
        } else if (atmxPhase === 'release') {
            if (chunks.getChunkNow(96, 0) === null) {
                console.info('ATMX_GATE_PASS: one-tick dormant admission, indirect load and ownership budgets, expiry without idle grace')
                atmxPhase = 'done'
            } else if (++atmxTicks > 100) {
                throw new Error('The controlled native footprint remained loaded')
            }
        }
    } catch (error) {
        atmxPhase = 'failed'
        console.error('ATMX_GATE_FAIL: ' + error)
        if (atmxFirstLease !== null) atmxFirstLease.close()
        if (atmxOtherLease !== null) atmxOtherLease.close()
    }
})
