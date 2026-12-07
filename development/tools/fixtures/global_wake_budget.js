// Exercise same-tick server-wide limits using two genuinely separate native dimensions.
const AtmxGate = Java.loadClass('atm10expanded.activity.DimensionWakeGate')
const AtmxBudget = Java.loadClass('atm10expanded.activity.DimensionWakeGate$Budget')
const AtmxLease = Java.loadClass('atm10expanded.activity.NativeRegionLease')
const AtmxRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const AtmxPos = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxChunk = Java.loadClass('net.minecraft.world.level.ChunkPos')
const AtmxSet = Java.loadClass('java.util.HashSet')
const AtmxList = Java.loadClass('java.util.ArrayList')
const AtmxStack = Java.loadClass('net.minecraft.world.item.ItemStack')
const AtmxItems = Java.loadClass('net.minecraft.world.item.Items')
const AtmxTeams = Java.loadClass('dev.ftb.mods.ftbteams.api.FTBTeamsAPI')
const AtmxColor = Java.loadClass('dev.ftb.mods.ftblibrary.icon.Color4I')
const atmxPos = new AtmxPos(1536, 110, 0)
const atmxMarker = new AtmxPos(1538, 110, 0)
const atmxBudget = new AtmxBudget(4096, 20, 9, 0, 0)
let atmxOther = null
let atmxOver = null
let atmxUnder = null
let atmxHopperOver = null
let atmxHopperUnder = null
let atmxCenters = null
let atmxProjection = null
let atmxTeams = null
let atmxTicks = 0
let atmxPhase = 'setup'
let atmxWinner = ''
let atmxOldOver = 0
let atmxOldUnder = 0
let atmxAwardsOver = 0
let atmxAwardsUnder = 0
let atmxNarrow = null
let atmxDeniedOver = 0
let atmxDeniedUnder = 0

function atmxRequire(condition, why) {
    if (!condition) throw new Error(why)
}
function atmxMarkerReady(level) {
    return level.getChunkSource().getChunkNow(96, 0) !== null
        && String(AtmxRegistry.BLOCK.getKey(level.getBlockState(atmxMarker).getBlock())) === 'minecraft:gold_block'
}
function atmxRequest(level) {
    AtmxGate.requestNextTick(level, atmxProjection, atmxProjection, atmxTeams, atmxBudget)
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
                    atmxOther = candidate
                    break
                }
            }
            if (!atmxMarkerReady(over) || atmxOther === null || !atmxMarkerReady(atmxOther)) return
            atmxCenters = new AtmxList()
            atmxCenters.add(new AtmxChunk(96, 0))
            atmxProjection = new AtmxSet()
            for (var x = 96; x < 101; x++) atmxProjection.add(new AtmxChunk(x, 0))
            atmxNarrow = new AtmxSet(atmxProjection)
            atmxNarrow.remove(new AtmxChunk(100, 0))
            atmxOver = new AtmxLease(over, 1)
            atmxUnder = new AtmxLease(atmxOther, 1)
            atmxHopperOver = over.getBlockEntity(atmxPos)
            atmxHopperUnder = atmxOther.getBlockEntity(atmxPos)
            atmxRequire(atmxHopperOver !== null && atmxHopperUnder !== null, 'Expected real hoppers in two dimensions')
            atmxTeams = new AtmxSet()
            var source = event.server.createCommandSourceStack()
            var team = AtmxTeams.api().getManager().createServerTeam(source, 'ATMXGlobalBudget', 'Disposable workload gate test', AtmxColor.WHITE)
            atmxTeams.add(team.getTeamId())
            atmxPhase = 'idle'
            console.info('ATMX_GLOBAL_READY: two native radius-one footprints with independent projections')
        }
        if (atmxPhase !== 'release') {
            atmxOver.renew(atmxCenters)
            atmxUnder.renew(atmxCenters)
        }
        if (atmxPhase === 'idle') {
            if (!over.getForcedChunks().isEmpty() || !atmxOther.getForcedChunks().isEmpty()) return
            if (++atmxTicks < 350) return
            atmxHopperOver.setItem(0, new AtmxStack(AtmxItems.COBBLESTONE, 64))
            atmxHopperUnder.setItem(0, new AtmxStack(AtmxItems.COBBLESTONE, 64))
            atmxRequest(over)
            atmxRequest(atmxOther)
            atmxPhase = 'contended'
            atmxTicks = 0
        } else if (atmxPhase === 'contended') {
            var first = AtmxGate.lastReceipt(over)
            var second = AtmxGate.lastReceipt(atmxOther)
            atmxRequire(first !== null && second !== null && first.tick() === second.tick()
                        && first.entity() === 5 && second.entity() === 5, 'Missing same-tick projected work in separate dimensions')
            var a = String(first.result())
            var b = String(second.result())
            atmxRequire((a === 'ADMITTED' && b === 'GLOBAL_LIMIT') || (b === 'ADMITTED' && a === 'GLOBAL_LIMIT'),
                        'A five-and-five projection bypassed the nine-cell global cap: ' + a + ' and ' + b)
            var current = a === 'ADMITTED' ? 'overworld' : 'nether'
            atmxRequire(current !== atmxWinner, 'The fixed vanilla level order won twice in a row')
            atmxWinner = current
            var movedOver = 64 - atmxHopperOver.getItem(0).getCount()
            var movedUnder = 64 - atmxHopperUnder.getItem(0).getCount()
            if (current === 'overworld') {
                atmxAwardsOver++
                atmxRequire(movedUnder === atmxDeniedUnder, 'The denied Nether hopper ran on an Overworld turn')
            } else {
                atmxAwardsUnder++
                atmxRequire(movedOver === atmxDeniedOver, 'The denied Overworld hopper ran on a Nether turn')
            }
            atmxDeniedOver = movedOver
            atmxDeniedUnder = movedUnder
            if (++atmxTicks < 40) {
                atmxRequest(over)
                atmxRequest(atmxOther)
                return
            }
            atmxRequire(atmxAwardsOver === 20 && atmxAwardsUnder === 20 && movedOver > 0 && movedUnder > 0,
                        'Both dimensions should have performed real work on 20 turns each')
            atmxOldOver = movedOver
            atmxOldUnder = movedUnder
            console.info('ATMX_GLOBAL_CONTENTION ' + JSON.stringify({
                ticks: 40, awardsOver: atmxAwardsOver, awardsUnder: atmxAwardsUnder,
                movedOver: movedOver, movedUnder: movedUnder, transfersOnDeniedTicks: 0
            }))
            atmxRequest(atmxWinner === 'overworld' ? atmxOther : over)
            atmxTicks = 0
            atmxPhase = 'handoff'
        } else if (atmxPhase === 'handoff') {
            var next = atmxWinner === 'overworld' ? atmxOther : over
            var result = AtmxGate.lastReceipt(next)
            atmxRequire(result !== null && String(result.result()) === 'ADMITTED' && result.entity() === 5,
                        'The released dimension did not free capacity on the next game tick')
            if (++atmxTicks < 24) {
                atmxRequest(next)
                return
            }
            var nowOver = 64 - atmxHopperOver.getItem(0).getCount()
            var nowUnder = 64 - atmxHopperUnder.getItem(0).getCount()
            atmxRequire((atmxWinner === 'overworld' ? nowOver === atmxOldOver && nowUnder > atmxOldUnder
                        : nowUnder === atmxOldUnder && nowOver > atmxOldOver), 'The budget handoff warmed the wrong dimension')
            console.info('ATMX_GLOBAL_HANDOFF ' + JSON.stringify({ticks: 24, movedOver: nowOver, movedUnder: nowUnder}))
            atmxPhase = 'spare'
            atmxTicks = 0
            AtmxGate.requestNextTick(over, atmxNarrow, atmxNarrow, atmxTeams, atmxBudget)
            atmxRequest(atmxOther)
        } else if (atmxPhase === 'spare') {
            var first = AtmxGate.lastReceipt(over)
            var second = AtmxGate.lastReceipt(atmxOther)
            atmxRequire(String(first.result()) === 'ADMITTED' && String(second.result()) === 'ADMITTED'
                        && first.tick() === second.tick() && first.entity() + second.entity() === 9,
                        'Both native dimensions should run when the total fits')
            if (++atmxTicks < 5) {
                AtmxGate.requestNextTick(over, atmxNarrow, atmxNarrow, atmxTeams, atmxBudget)
                atmxRequest(atmxOther)
                return
            }
            console.info('ATMX_GLOBAL_SPARE ' + JSON.stringify({ticks: 5, jointEntities: 9}))
            atmxRequire(over.setChunkForced(96, 0, true), 'Could not force one test chunk awake')
            atmxPhase = 'awake'
            atmxTicks = 0
            atmxRequest(over)
            atmxRequest(atmxOther)
        } else if (atmxPhase === 'awake') {
            var first = AtmxGate.lastReceipt(over)
            var second = AtmxGate.lastReceipt(atmxOther)
            atmxRequire(!over.getForcedChunks().isEmpty() && String(second.result()) === 'ADMITTED'
                        && first.tick() !== second.tick() && second.entity() === 5,
                        'An already-awake dimension reserved dormant capacity')
            if (++atmxTicks < 6) {
                atmxRequest(over)
                atmxRequest(atmxOther)
                return
            }
            atmxRequire(over.setChunkForced(96, 0, false), 'Could not release the temporary forced chunk')
            console.info('ATMX_GLOBAL_AWAKE ' + JSON.stringify({ticks: 6, dormantEntities: 5}))
            atmxOver.close()
            atmxUnder.close()
            atmxPhase = 'release'
            atmxTicks = 0
        } else if (atmxPhase === 'release') {
            if (over.getChunkSource().getChunkNow(96, 0) === null && atmxOther.getChunkSource().getChunkNow(96, 0) === null) {
                console.info('ATMX_GLOBAL_PASS: two worlds shared turns, filled spare capacity and excluded an already-awake world')
                atmxPhase = 'done'
            } else if (++atmxTicks > 100) {
                throw new Error('A test footprint remained resident')
            }
        }
    } catch (error) {
        atmxPhase = 'failed'
        console.error('ATMX_GLOBAL_FAIL: ' + error)
        if (atmxOver !== null) atmxOver.close()
        if (atmxUnder !== null) atmxUnder.close()
    }
})
