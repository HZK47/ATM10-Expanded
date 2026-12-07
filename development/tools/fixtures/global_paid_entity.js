// Reserve nine projected entity cells in one dimension and test payment in the other.
const AtmxGate = Java.loadClass('atm10expanded.activity.DimensionWakeGate')
const AtmxBudget = Java.loadClass('atm10expanded.activity.DimensionWakeGate$Budget')
const AtmxPayment = Java.loadClass('atm10expanded.activity.DimensionWakeGate$Payment')
const AtmxTier = Java.loadClass('atm10expanded.activity.DimensionWakeGate$Tier')
const AtmxLease = Java.loadClass('atm10expanded.activity.NativeRegionLease')
const AtmxPowered = Java.loadClass('atm10expanded.activity.PoweredResidency')
const AtmxPolicy = Java.loadClass('atm10expanded.activity.LiveResidencyPolicy')
const AtmxLimits = Java.loadClass('atm10expanded.activity.AdmissionPlanner$Limits')
const AtmxRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const AtmxPos = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxChunk = Java.loadClass('net.minecraft.world.level.ChunkPos')
const AtmxSet = Java.loadClass('java.util.HashSet')
const AtmxList = Java.loadClass('java.util.ArrayList')
const AtmxStack = Java.loadClass('net.minecraft.world.item.ItemStack')
const AtmxItems = Java.loadClass('net.minecraft.world.item.Items')
const AtmxItem = Java.loadClass('net.minecraft.world.entity.item.ItemEntity')
const AtmxBox = Java.loadClass('net.minecraft.world.phys.AABB')
const AtmxUuid = Java.loadClass('java.util.UUID')
const atmxOwner = AtmxUuid.fromString('12340000-0000-4000-8000-000000000103')
const atmxPos = new AtmxPos(1536, 110, 0)
const atmxMarker = new AtmxPos(1538, 110, 0)
const atmxTilePos = new AtmxPos(1546, 110, 0)
const atmxCenter = new AtmxChunk(96, 0)
const atmxWide = new AtmxBudget(4096, 30, 9, 0, 0)
let atmxNether = null
let atmxOverLease = null
let atmxUnderLease = null
let atmxOverHopper = null
let atmxUnderHopper = null
let atmxTile = null
let atmxItem = null
let atmxCoordinator = null
let atmxSelected = null
let atmxProjected = null
let atmxTeams = null
let atmxPhase = 'setup'
let atmxTicks = 0
let atmxBeforeAge = 0
let atmxJoules = 0
let atmxPaid = 0
let atmxDeferred = 0
let atmxTransfers = 0
let atmxPrevious = ''
let atmxLastPaidTick = 0

function atmxRequire(condition, why) {
    if (!condition) throw new Error(why)
}
function atmxMarkerReady(level) {
    return level.getChunkSource().getChunkNow(96, 0) !== null
        && String(AtmxRegistry.BLOCK.getKey(level.getBlockState(atmxMarker).getBlock())) === 'minecraft:gold_block'
}
function atmxAskBoth(over) {
    AtmxGate.requestNextTick(over, atmxProjected, atmxProjected, atmxTeams, atmxWide)
    atmxAskEntity()
}
function atmxAskEntity() {
    atmxTile.getEnergyContainer().setEnergy(125000)
    var entries = new AtmxList()
    entries.add(new AtmxPayment(atmxTile, atmxCenter, AtmxTier.ENTITIES))
    AtmxGate.requestPaidNextTick(atmxNether, entries, atmxTeams, atmxWide)
}

ServerEvents.tick(event => {
    if (atmxPhase === 'done' || atmxPhase === 'failed') return
    try {
        var over = event.server.overworld()
        if (atmxPhase === 'setup') {
            var levels = event.server.getAllLevels().iterator()
            while (levels.hasNext()) {
                var candidate = levels.next()
                if (String(candidate.dimension).includes('minecraft:the_nether')) {
                    atmxNether = candidate
                    break
                }
            }
            if (!atmxMarkerReady(over) || atmxNether === null || !atmxMarkerReady(atmxNether)) return
            atmxSelected = new AtmxList()
            atmxSelected.add(atmxCenter)
            atmxProjected = new AtmxSet()
            for (var x = 96; x < 105; x++) atmxProjected.add(new AtmxChunk(x, 0))
            atmxOverLease = new AtmxLease(over, 1)
            atmxUnderLease = new AtmxLease(atmxNether, 2)
            atmxOverHopper = over.getBlockEntity(atmxPos)
            atmxUnderHopper = atmxNether.getBlockEntity(atmxPos)
            atmxTile = atmxNether.getBlockEntity(atmxTilePos)
            var items = atmxNether.getEntitiesOfClass(AtmxItem, new AtmxBox(1541, 109, 2, 1545, 115, 6))
            atmxRequire(atmxTile !== null && atmxOverHopper !== null && atmxUnderHopper !== null && items.size() === 1,
                        'Expected a native payer, hoppers and one dropped item')
            atmxItem = items.get(0)
            atmxTile.getSecurity().setOwnerUUID(atmxOwner)
            var team = AtmxPolicy.ownerTeam(atmxTile).orElseThrow()
            atmxTeams = new AtmxSet()
            atmxTeams.add(team.getTeamId())
            atmxCoordinator = new AtmxPowered(event.server, new AtmxLimits(25, 9, 4, 0, 3, 10))
            atmxCoordinator.register(atmxTile, String(team.getTeamId()))
            atmxPhase = 'idle'
            console.info('ATMX_GLOBAL_READY: paid entity and reserve fixtures ready')
        }
        if (atmxPhase !== 'release') {
            atmxOverLease.renew(atmxSelected)
            atmxUnderLease.renew(atmxSelected)
        }
        if (atmxPhase === 'idle') {
            if (!over.getForcedChunks().isEmpty() || !atmxNether.getForcedChunks().isEmpty()) return
            if (++atmxTicks < 350) return
            atmxOverHopper.setItem(0, new AtmxStack(AtmxItems.COBBLESTONE, 64))
            atmxUnderHopper.setItem(0, new AtmxStack(AtmxItems.COBBLESTONE, 64))
            atmxBeforeAge = atmxItem.getAge()
            atmxAskBoth(over)
            atmxTicks = 0
            atmxPhase = 'contended'
        } else if (atmxPhase === 'contended') {
            var primary = AtmxGate.lastReceipt(over)
            var payer = AtmxGate.lastReceipt(atmxNether)
            atmxRequire(primary !== null && payer !== null && primary.tick() === payer.tick()
                        && primary.entity() === 9 && payer.entity() === 1, 'Missing measured competing footprints')
            var outcome = String(payer.result())
            atmxRequire(outcome !== atmxPrevious, 'The real paid grant failed to alternate with the nine-cell fixture')
            atmxPrevious = outcome
            var moved = 64 - atmxUnderHopper.getItem(0).getCount()
            if (outcome === 'ADMITTED') {
                atmxRequire(String(primary.result()) === 'GLOBAL_LIMIT'
                            && payer.chargedJoules() === 125000 && atmxTile.getEnergyContainer().getEnergy() === 0,
                            'The funded Nether turn did not bill the exact native tariff: ' + payer)
                atmxPaid++
                atmxJoules += payer.chargedJoules()
            } else {
                atmxRequire(outcome === 'GLOBAL_LIMIT' && String(primary.result()) === 'ADMITTED'
                            && payer.chargedJoules() === 0 && atmxTile.getEnergyContainer().getEnergy() === 125000
                            && moved === atmxTransfers,
                            'The deferred Nether turn spent power or ran machinery: ' + payer)
                atmxDeferred++
            }
            atmxRequire(atmxItem.getAge() - atmxBeforeAge === atmxPaid, 'The dropped item aged outside paid ticks')
            atmxTransfers = moved
            if (++atmxTicks < 32) {
                atmxAskBoth(over)
                return
            }
            atmxRequire(atmxPaid === 16 && atmxDeferred === 16 && moved > 0, 'Expected 16 paid and 16 unbilled turns')
            console.info('ATMX_GLOBAL_UNBILLED ' + JSON.stringify({
                result: 'GLOBAL_LIMIT', charged: 0, ticks: atmxDeferred, hopperMoved: 0, itemAgeDelta: 0
            }))
            console.info('ATMX_GLOBAL_ENTITY_BILLED ' + JSON.stringify({
                charged: atmxJoules, ticks: atmxPaid, hopperMoved: moved, itemAgeDelta: atmxPaid
            }))
            atmxBeforeAge = atmxItem.getAge()
            atmxJoules = 0
            atmxAskEntity()
            atmxTicks = 0
            atmxPhase = 'paid'
        } else if (atmxPhase === 'paid') {
            var receipt = AtmxGate.lastReceipt(atmxNether)
            atmxRequire(receipt !== null && String(receipt.result()) === 'ADMITTED'
                        && receipt.chargedJoules() === 125000 && atmxTile.getEnergyContainer().getEnergy() === 0,
                        'An active entity tick did not debit its full native tariff: ' + receipt)
            atmxJoules += receipt.chargedJoules()
            if (++atmxTicks < 16) {
                atmxAskEntity()
                return
            }
            var moved = 64 - atmxUnderHopper.getItem(0).getCount()
            var aged = atmxItem.getAge() - atmxBeforeAge
            atmxRequire(moved > 0 && aged === 16, 'Expected actual hopper and entity processing for the paid ticks')
            console.info('ATMX_GLOBAL_ENTITY_SOLO ' + JSON.stringify({
                charged: atmxJoules, ticks: 16, hopperMoved: moved - atmxTransfers, itemAgeDelta: aged
            }))
            atmxRequire(atmxNether.setChunkForced(96, 0, true), 'Could not wake the paid test chunk natively')
            atmxBeforeAge = atmxItem.getAge()
            atmxLastPaidTick = receipt.tick()
            atmxTicks = 0
            atmxPhase = 'awake'
            atmxAskEntity()
        } else if (atmxPhase === 'awake') {
            var receipt = AtmxGate.lastReceipt(atmxNether)
            atmxRequire(receipt.tick() === atmxLastPaidTick && atmxTile.getEnergyContainer().getEnergy() === 125000,
                        'A redundant request billed for a world already awake under native rules')
            atmxTicks++
            atmxRequire(atmxItem.getAge() - atmxBeforeAge === atmxTicks, 'The independent native wake did not process the item')
            if (atmxTicks < 6) {
                atmxAskEntity()
                return
            }
            atmxRequire(atmxNether.setChunkForced(96, 0, false), 'Could not remove the test force-load')
            console.info('ATMX_GLOBAL_AWAKE_UNBILLED ' + JSON.stringify({ticks: 6, itemAgeDelta: 6, charged: 0}))
            atmxCoordinator.close()
            atmxCoordinator = null
            atmxOverLease.close()
            atmxUnderLease.close()
            atmxPhase = 'release'
            atmxTicks = 0
        } else if (atmxPhase === 'release') {
            if (over.getChunkSource().getChunkNow(96, 0) === null && atmxNether.getChunkSource().getChunkNow(96, 0) === null) {
                console.info('ATMX_GLOBAL_PASS: fixed native order shared turns, deferred ticks cost zero, and paid ticks processed and released')
                atmxPhase = 'done'
            } else if (++atmxTicks > 100) {
                throw new Error('A paid workload footprint remained resident')
            }
        }
    } catch (error) {
        atmxPhase = 'failed'
        console.error('ATMX_GLOBAL_FAIL: ' + error)
        if (atmxCoordinator !== null) atmxCoordinator.close()
        if (atmxOverLease !== null) atmxOverLease.close()
        if (atmxUnderLease !== null) atmxUnderLease.close()
    }
})
