// A paid radius-zero entity profile with real aging, ordinary ticking and protection boundaries.
const Entities = Java.loadClass('atm10expanded.activity.ScopedEntityTicks')
const EntityPay = Java.loadClass('atm10expanded.activity.ScopedEntityTicks$Payment')
const Machines = Java.loadClass('atm10expanded.activity.ScopedMachineTicks')
const MachinePay = Java.loadClass('atm10expanded.activity.ScopedMachineTicks$Payment')
const EntResidency = Java.loadClass('atm10expanded.activity.PoweredResidency')
const EntPolicy = Java.loadClass('atm10expanded.activity.LiveResidencyPolicy')
const EntLimits = Java.loadClass('atm10expanded.activity.AdmissionPlanner$Limits')
const EntLease = Java.loadClass('atm10expanded.activity.NativeRegionLease')
const EntChunk = Java.loadClass('net.minecraft.world.level.ChunkPos')
const EntPos = Java.loadClass('net.minecraft.core.BlockPos')
const EntArray = Java.loadClass('java.util.ArrayList')
const EntBox = Java.loadClass('net.minecraft.world.phys.AABB')
const EntItem = Java.loadClass('net.minecraft.world.entity.item.ItemEntity')
const EntCow = Java.loadClass('net.minecraft.world.entity.animal.Cow')
const EntSheep = Java.loadClass('net.minecraft.world.entity.animal.Sheep')
const EntStack = Java.loadClass('net.minecraft.world.item.ItemStack')
const EntItems = Java.loadClass('net.minecraft.world.item.Items')
const EntRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const EntUid = Java.loadClass('java.util.UUID')
const EntTeams = Java.loadClass('dev.ftb.mods.ftbteams.api.FTBTeamsAPI')
const EntClaims = Java.loadClass('dev.ftb.mods.ftbchunks.api.FTBChunksAPI')
const EntDimPos = Java.loadClass('dev.ftb.mods.ftblibrary.math.ChunkDimPos')
const EntColor = Java.loadClass('dev.ftb.mods.ftblibrary.icon.Color4I')
const entCenter = new EntChunk(96, 0)
const entOutside = new EntChunk(104, 0)
const entOwner = EntUid.fromString('12340000-0000-4000-8000-000000000103')
const entHopperPos = new EntPos(1540, 200, 4)
const entPayerPos = new EntPos(1544, 200, 4)
const entMarker = new EntPos(1547, 200, 4)
let entPhase = 'setup'
let entTicks = 0
let entMainLease = null
let entOutsideLease = null
let entMainCells = null
let entOutsideCells = null
let entPayer = null
let entCoordinator = null
let entHopper = null
let entSelectedItem = null
let entNearEdge = null
let entCow = null
let entSheep = null
let entDistant = null
let entBaseline = null

function entCheck(test, message) {
    if (!test) throw new Error(message)
}
function entOne(level, type, x, z) {
    var found = level.getEntitiesOfClass(type, new EntBox(x - .48, 199, z - .48, x + .48, 205, z + .48))
    entCheck(found.size() === 1, 'Expected one native entity at ' + x + ', ' + z + ', got ' + found.size())
    return found.get(0)
}
function entAsk(level, energy, machines) {
    entPayer.getEnergyContainer().setEnergy(energy)
    var entities = new EntArray()
    entities.add(new EntityPay(entPayer, entCenter))
    Entities.requestNextTick(level, entities)
    if (machines) {
        var payments = new EntArray()
        payments.add(new MachinePay(entPayer, entCenter))
        Machines.requestNextTick(level, payments)
    }
}
function entReceipt(level, state, joules) {
    var receipt = Entities.lastReceipt(level)
    entCheck(receipt !== null && String(receipt.result()) === state && receipt.chargedJoules() === joules,
             'Expected ' + state + ' and debit ' + joules + ', got ' + receipt)
    return receipt
}
function entSample() {
    return {item: entSelectedItem.getAge(), cow: entCow.getAge(), edge: entNearEdge.getAge(),
            sheep: entSheep.getAge(), distant: entDistant.getAge()}
}
function entCheckWork(activity, delta) {
    entCheck(activity.item - entBaseline.item === delta && activity.cow - entBaseline.cow === delta,
             'Item and cow must each age exactly ' + delta + ' ticks, observed ' + JSON.stringify(activity) +
             ' starting at ' + JSON.stringify(entBaseline))
    entCheck(activity.edge === entBaseline.edge && activity.sheep === entBaseline.sheep,
             'An edge entity or an unverified species was ticked')
}

ServerEvents.tick(event => {
    if (entPhase === 'failed' || entPhase === 'done') return
    try {
        var level = event.server.overworld()
        var cache = level.getChunkSource()
        if (entPhase === 'setup') {
            if (cache.getChunkNow(96, 0) === null || cache.getChunkNow(104, 0) === null) return
            if (String(EntRegistry.BLOCK.getKey(level.getBlockState(entMarker).getBlock())) !== 'minecraft:gold_block') return
            entSelectedItem = entOne(level, EntItem, 1544.5, 8.5)
            entNearEdge = entOne(level, EntItem, 1537.5, 5.5)
            entCow = entOne(level, EntCow, 1546.5, 10.5)
            entSheep = entOne(level, EntSheep, 1540.5, 10.5)
            entDistant = entOne(level, EntItem, 1668.5, 8.5)
            entPayer = level.getBlockEntity(entPayerPos)
            entHopper = level.getBlockEntity(entHopperPos)
            entCheck(entPayer !== null && entHopper !== null, 'Expected a native energy buffer and hopper')
            entPayer.getSecurity().setOwnerUUID(entOwner)
            var team = EntPolicy.ownerTeam(entPayer).orElseThrow()
            entCoordinator = new EntResidency(event.server, new EntLimits(25, 9, 4, 0, 3, 10))
            entCoordinator.register(entPayer, String(team.getTeamId()))
            entMainLease = new EntLease(level, 0)
            entOutsideLease = new EntLease(level, 2)
            entMainCells = new EntArray()
            entOutsideCells = new EntArray()
            entMainCells.add(entCenter)
            entOutsideCells.add(entOutside)
            entPhase = 'idle'
            console.info('ATMX_ENTITY_SCOPE_READY staged selected entities, protected controls and a payer')
        }
        if (entPhase !== 'release') {
            entMainLease.renew(entMainCells)
            entOutsideLease.renew(entOutsideCells)
        }
        if (entPhase === 'idle') {
            if (!level.getForcedChunks().isEmpty() || ++entTicks < 350) return
            entCheck(!level.isPositionEntityTicking(entHopperPos), 'Selected cell must be data-resident only')
            entHopper.setItem(0, new EntStack(EntItems.COBBLESTONE, 64))
            entBaseline = entSample()
            entAsk(level, 124999, false)
            entPhase = 'underfunded'
        } else if (entPhase === 'underfunded') {
            entReceipt(level, 'POWER', 0)
            entCheckWork(entSample(), 0)
            entCheck(entPayer.getEnergyContainer().getEnergy() === 124999, 'Underfunded work changed stored power')
            console.info('ATMX_ENTITY_SCOPE_UNFUNDED ' + JSON.stringify({joules: 0, ageDelta: 0}))
            entAsk(level, 137500, true)
            entTicks = 0
            entPhase = 'dormant'
        } else if (entPhase === 'dormant') {
            var receipt = entReceipt(level, 'ADMITTED', 125000)
            var machine = Machines.lastReceipt(level)
            entCheck(receipt.entities() === 2 && machine !== null && String(machine.result()) === 'ADMITTED' &&
                     machine.chargedJoules() === 12500 && entPayer.getEnergyContainer().getEnergy() === 0,
                     'Both scopes should use the same paid cell without promoting its ticket')
            entCheck(!level.shouldTickBlocksAt(entHopperPos) && !level.isPositionEntityTicking(entHopperPos),
                     'Scoped activity changed general block or entity eligibility')
            var activity = entSample()
            entCheckWork(activity, ++entTicks)
            entCheck(activity.distant === entBaseline.distant, 'Dormant scope awakened unrelated native entities')
            if (entTicks < 16) {
                entAsk(level, 137500, true)
                return
            }
            entCheck(entHopper.getItem(0).getCount() === 62, 'Two compatible paid hopper transfers were expected')
            console.info('ATMX_ENTITY_SCOPE_DORMANT ' + JSON.stringify({
                ticks: 16, entityJoules: 2000000, machineryJoules: 200000, itemAge: 16, cowAge: 16,
                hopperMoved: 2, edgeAge: 0, unsupportedAge: 0, unrelatedAge: 0
            }))
            entBaseline = activity
            entTicks = 0
            entPhase = 'no-grace'
        } else if (entPhase === 'no-grace') {
            entCheckWork(entSample(), 0)
            if (++entTicks < 16) return
            console.info('ATMX_ENTITY_SCOPE_NO_GRACE ' + JSON.stringify({ticks: 16, itemAge: 0, cowAge: 0}))
            entCheck(level.setChunkForced(104, 0, true), 'Could not wake the dimension independently')
            entAsk(level, 125000, false)
            entTicks = 0
            entPhase = 'awake'
        } else if (entPhase === 'awake') {
            entReceipt(level, 'ADMITTED', 125000)
            var activity = entSample()
            entCheckWork(activity, ++entTicks)
            if (entTicks < 16) {
                entAsk(level, 125000, false)
                return
            }
            entCheck(activity.distant > entBaseline.distant, 'The independent native wake did not affect its own entity')
            console.info('ATMX_ENTITY_SCOPE_AWAKE ' + JSON.stringify({ticks: 16, itemAge: 16, cowAge: 16, joules: 2000000}))
            entCheck(level.setChunkForced(96, 0, true), 'Could not make the selected cell naturally active')
            entTicks = 0
            entPhase = 'wait-natural'
        } else if (entPhase === 'wait-natural') {
            if (!level.isPositionEntityTicking(entHopperPos)) {
                if (++entTicks > 100) throw new Error('Waited for natural entity ticking')
                return
            }
            entBaseline = entSample()
            entAsk(level, 125000, false)
            entPhase = 'natural'
        } else if (entPhase === 'natural') {
            entReceipt(level, 'NATURAL', 0)
            var activity = entSample()
            entCheck(activity.item === entBaseline.item + 1 && activity.cow === entBaseline.cow + 1 &&
                     entPayer.getEnergyContainer().getEnergy() === 125000,
                     'Native work did not advance exactly once without a fee')
            console.info('ATMX_ENTITY_SCOPE_NATURAL ' + JSON.stringify({itemAge: 1, cowAge: 1, joules: 0}))
            var source = event.server.createCommandSourceStack()
            var foreign = EntTeams.api().getManager().createServerTeam(source, 'ATMXEntityNeighbor', 'Fixture neighboring claim', EntColor.WHITE)
            var claim = EntClaims.api().getManager().getOrCreateData(foreign).claim(source,
                    new EntDimPos(level, new EntPos(1553, 200, 4)), false)
            entCheck(claim.isSuccess(), 'Could not create foreign neighbor claim')
            entCheck(level.setChunkForced(96, 0, false), 'Could not release natural selection')
            entTicks = 0
            entPhase = 'wait-foreign'
        } else if (entPhase === 'wait-foreign') {
            if (level.isPositionEntityTicking(entHopperPos)) {
                if (++entTicks > 100) throw new Error('Waited for native entity eligibility to end')
                return
            }
            entBaseline = entSample()
            entAsk(level, 125000, false)
            entPhase = 'foreign'
        } else if (entPhase === 'foreign') {
            entReceipt(level, 'FOREIGN_CLAIM', 0)
            entCheckWork(entSample(), 0)
            entCheck(entPayer.getEnergyContainer().getEnergy() === 125000, 'A forbidden footprint charged power')
            console.info('ATMX_ENTITY_SCOPE_FOREIGN ' + JSON.stringify({joules: 0, ageDelta: 0}))
            level.setChunkForced(104, 0, false)
            entMainLease.close()
            entOutsideLease.close()
            entCoordinator.close()
            entCoordinator = null
            entTicks = 0
            entPhase = 'release'
        } else if (entPhase === 'release') {
            if (cache.getChunkNow(96, 0) === null && cache.getChunkNow(104, 0) === null) {
                console.info('ATMX_ENTITY_SCOPE_PASS paid native entity ticks, overlap, natural handoff, claims and release')
                entPhase = 'done'
            } else if (++entTicks > 130) throw new Error('The fixture leases did not release')
        }
    } catch (error) {
        entPhase = 'failed'
        console.error('ATMX_ENTITY_SCOPE_FAIL ' + error)
        if (entMainLease !== null) entMainLease.close()
        if (entOutsideLease !== null) entOutsideLease.close()
        if (entCoordinator !== null) entCoordinator.close()
    }
})
