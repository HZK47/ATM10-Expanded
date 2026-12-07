// Same native dormant gate with a real Mekanism stabilizer paying at tick admission.
const AtmxGate = Java.loadClass('atm10expanded.activity.DimensionWakeGate')
const AtmxBudget = Java.loadClass('atm10expanded.activity.DimensionWakeGate$Budget')
const AtmxPayment = Java.loadClass('atm10expanded.activity.DimensionWakeGate$Payment')
const AtmxTier = Java.loadClass('atm10expanded.activity.DimensionWakeGate$Tier')
const AtmxRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const AtmxPowered = Java.loadClass('atm10expanded.activity.PoweredResidency')
const AtmxPolicy = Java.loadClass('atm10expanded.activity.LiveResidencyPolicy')
const AtmxLimits = Java.loadClass('atm10expanded.activity.AdmissionPlanner$Limits')
const AtmxLease = Java.loadClass('atm10expanded.activity.NativeRegionLease')
const AtmxChunk = Java.loadClass('net.minecraft.world.level.ChunkPos')
const AtmxPos = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxList = Java.loadClass('java.util.ArrayList')
const AtmxSet = Java.loadClass('java.util.HashSet')
const AtmxUuid = Java.loadClass('java.util.UUID')
const AtmxItems = Java.loadClass('net.minecraft.world.item.Items')
const AtmxStack = Java.loadClass('net.minecraft.world.item.ItemStack')
const AtmxTeams = Java.loadClass('dev.ftb.mods.ftbteams.api.FTBTeamsAPI')
const AtmxClaims = Java.loadClass('dev.ftb.mods.ftbchunks.api.FTBChunksAPI')
const AtmxColor = Java.loadClass('dev.ftb.mods.ftblibrary.icon.Color4I')
const AtmxDimPos = Java.loadClass('dev.ftb.mods.ftblibrary.math.ChunkDimPos')
const atmxMain = new AtmxChunk(96, 0)
const atmxOther = new AtmxChunk(104, 0)
const atmxRemote = new AtmxChunk(98, 2)
const atmxMainPos = new AtmxPos(1536, 200, 0)
const atmxOtherPos = new AtmxPos(1664, 200, 0)
const atmxTilePos = new AtmxPos(1544, 200, 0)
const atmxMarker = new AtmxPos(1538, 200, 1)
const atmxOwner = AtmxUuid.fromString('12340000-0000-4000-8000-000000000103')
const atmxBudget = new AtmxBudget(4096, 40, 9, 40, 9)
let atmxPrimaryLease = null
let atmxOtherLease = null
let atmxPrimarySelection = null
let atmxOtherSelection = null
let atmxTeams = null
let atmxCoordinator = null
let atmxTile = null
let atmxHopper = null
let atmxOtherHopper = null
let atmxPhase = 'setup'
let atmxTicks = 0
let atmxTotal = 0
let atmxAfterBilled = 0

function atmxCheck(condition, why) {
    if (!condition) throw new Error(why)
}
function atmxAsk(level, center, joules) {
    atmxTile.getEnergyContainer().setEnergy(joules)
    var payments = new AtmxList()
    payments.add(new AtmxPayment(atmxTile, center, AtmxTier.MACHINERY))
    AtmxGate.requestPaidNextTick(level, payments, atmxTeams, atmxBudget)
}
function atmxReceipt(level, expected, charged, marker) {
    var receipt = AtmxGate.lastReceipt(level)
    atmxCheck(receipt !== null && String(receipt.result()) === expected && receipt.chargedJoules() === charged,
              'Expected ' + expected + ' with ' + charged + ' Joules, got ' + receipt)
    if (marker !== '') console.info(marker + ' ' + JSON.stringify({
        result: expected, charged: charged, remaining: atmxTile.getEnergyContainer().getEnergy()
    }))
    return receipt
}

ServerEvents.tick(event => {
    if (atmxPhase === 'done' || atmxPhase === 'failed') return
    try {
        var level = event.server.overworld()
        var cache = level.getChunkSource()
        if (atmxPhase === 'setup') {
            if (cache.getChunkNow(96, 0) === null) return
            if (String(AtmxRegistry.BLOCK.getKey(level.getBlockState(atmxMarker).getBlock())) !== 'minecraft:gold_block') return
            atmxHopper = level.getBlockEntity(atmxMainPos)
            atmxOtherHopper = level.getBlockEntity(atmxOtherPos)
            atmxTile = level.getBlockEntity(atmxTilePos)
            atmxCheck(atmxHopper !== null && atmxOtherHopper !== null && atmxTile !== null, 'Expected two hoppers and a payer')
            atmxTile.getSecurity().setOwnerUUID(atmxOwner)
            atmxTile.toggleChunkLoadingAt(4, 4)
            atmxCheck(atmxTile.getChunkSet().contains(atmxRemote), 'The unready fixture cell was not selected')
            var team = AtmxPolicy.ownerTeam(atmxTile).orElseThrow()
            atmxTeams = new AtmxSet()
            atmxTeams.add(team.getTeamId())
            atmxCoordinator = new AtmxPowered(event.server, new AtmxLimits(25, 9, 4, 0, 3, 10))
            atmxCoordinator.register(atmxTile, String(team.getTeamId()))
            atmxPrimaryLease = new AtmxLease(level, 1)
            atmxOtherLease = new AtmxLease(level, 1)
            atmxPrimarySelection = new AtmxList()
            atmxOtherSelection = new AtmxList()
            atmxPrimarySelection.add(atmxMain)
            atmxOtherSelection.add(atmxOther)
            var source = event.server.createCommandSourceStack()
            var foreign = AtmxTeams.api().getManager().createServerTeam(source, 'ATMXPaymentForeign', 'Foreign claim', AtmxColor.WHITE)
            var result = AtmxClaims.api().getManager().getOrCreateData(foreign).claim(source, new AtmxDimPos(level, atmxOtherPos), false)
            atmxCheck(result.isSuccess(), 'The foreign claim was not applied')
            atmxPhase = 'idle'
            console.info('ATMX_GATE_READY: staged the native payer and two separate hoppers')
        }
        if (atmxPhase !== 'release') atmxPrimaryLease.renew(atmxPrimarySelection)
        if (atmxOtherLease !== null) atmxOtherLease.renew(atmxOtherSelection)
        if (atmxPhase === 'idle') {
            if (!level.getForcedChunks().isEmpty()) return
            if (++atmxTicks < 350) return
            atmxHopper.setItem(0, new AtmxStack(AtmxItems.COBBLESTONE, 64))
            atmxOtherHopper.setItem(0, new AtmxStack(AtmxItems.COBBLESTONE, 64))
            atmxAsk(level, atmxMain, 40000)
            atmxPhase = 'foreign'
        } else if (atmxPhase === 'foreign') {
            atmxReceipt(level, 'FOREIGN_CLAIM', 0, 'ATMX_GATE_FOREIGN')
            atmxCheck(atmxTile.getEnergyContainer().getEnergy() === 40000, 'Foreign workload was billed')
            atmxOtherLease.close()
            atmxOtherLease = null
            atmxTicks = 0
            atmxPhase = 'wait-unrelated'
        } else if (atmxPhase === 'wait-unrelated') {
            atmxTicks++
            if (cache.getChunkNow(104, 0) !== null || atmxTicks < 12) {
                if (atmxTicks > 100) throw new Error('Unrelated holder did not unload')
                return
            }
            atmxAsk(level, atmxRemote, 40000)
            atmxPhase = 'not-ready'
        } else if (atmxPhase === 'not-ready') {
            atmxReceipt(level, 'NOT_READY', 0, 'ATMX_GATE_NOT_READY')
            atmxCheck(atmxTile.getEnergyContainer().getEnergy() === 40000, 'Unready scope was billed')
            atmxAsk(level, atmxMain, 12499)
            atmxPhase = 'unfunded'
        } else if (atmxPhase === 'unfunded') {
            atmxReceipt(level, 'POWER', 0, 'ATMX_GATE_UNFUNDED')
            atmxCheck(atmxTile.getEnergyContainer().getEnergy() === 12499 && atmxHopper.getItem(0).getCount() === 64,
                      'Insufficient payment changed the buffer or activated the hopper')
            atmxAsk(level, atmxMain, 12500)
            atmxPhase = 'billed'
            atmxTicks = 0
        } else if (atmxPhase === 'billed') {
            var receipt = atmxReceipt(level, 'ADMITTED', 12500, '')
            atmxCheck(atmxTile.getEnergyContainer().getEnergy() === 0, 'Actual native payer balance differs from the receipt')
            atmxTotal += receipt.chargedJoules()
            if (++atmxTicks < 16) {
                atmxAsk(level, atmxMain, 12500)
            } else {
                atmxAfterBilled = atmxHopper.getItem(0).getCount()
                atmxCheck(atmxAfterBilled < 64, 'The machine had no real output after billed ticks')
                console.info('ATMX_GATE_BILLED ' + JSON.stringify({
                    joules: atmxTotal, paidTicks: 16, transferred: 64 - atmxAfterBilled
                }))
                atmxTile.getEnergyContainer().setEnergy(40000)
                atmxTicks = 0
                atmxPhase = 'unrenewed'
            }
        } else if (atmxPhase === 'unrenewed') {
            if (++atmxTicks < 40) return
            atmxCheck(atmxHopper.getItem(0).getCount() === atmxAfterBilled, 'The paid lease renewed idle grace')
            atmxCheck(atmxTile.getEnergyContainer().getEnergy() === 40000, 'The managed payer resumed native legacy billing')
            console.info('ATMX_GATE_NO_GRACE ' + JSON.stringify({ticks: 40, charged: 0, transferred: 0}))
            atmxCoordinator.close()
            atmxCoordinator = null
            // Empty the now-unmanaged buffer before its next physical tick.
            atmxTile.getEnergyContainer().setEnergy(0)
            atmxPrimaryLease.close()
            atmxTicks = 0
            atmxPhase = 'release'
        } else if (atmxPhase === 'release') {
            if (cache.getChunkNow(96, 0) === null) {
                console.info('ATMX_GATE_PASS: atomic dormant processing and real buffer debit with failure and release checks')
                atmxPhase = 'done'
            } else if (++atmxTicks > 100) {
                throw new Error('The native paid footprint did not release')
            }
        }
    } catch (error) {
        atmxPhase = 'failed'
        console.error('ATMX_GATE_FAIL: ' + error)
        if (atmxPrimaryLease !== null) atmxPrimaryLease.close()
        if (atmxOtherLease !== null) atmxOtherLease.close()
        if (atmxCoordinator !== null) atmxCoordinator.close()
    }
})
