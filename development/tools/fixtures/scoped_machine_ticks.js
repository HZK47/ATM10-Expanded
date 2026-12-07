// Powered machines at a data-radius ticket, in an idle and an independently awake dimension.
const Scope = Java.loadClass('atm10expanded.activity.ScopedMachineTicks')
const ScopePayment = Java.loadClass('atm10expanded.activity.ScopedMachineTicks$Payment')
const ScopeResidency = Java.loadClass('atm10expanded.activity.PoweredResidency')
const ScopePolicy = Java.loadClass('atm10expanded.activity.LiveResidencyPolicy')
const ScopeLimits = Java.loadClass('atm10expanded.activity.AdmissionPlanner$Limits')
const ScopeLease = Java.loadClass('atm10expanded.activity.NativeRegionLease')
const ScopeChunk = Java.loadClass('net.minecraft.world.level.ChunkPos')
const ScopePos = Java.loadClass('net.minecraft.core.BlockPos')
const ScopeArray = Java.loadClass('java.util.ArrayList')
const ScopeStack = Java.loadClass('net.minecraft.world.item.ItemStack')
const ScopeItems = Java.loadClass('net.minecraft.world.item.Items')
const ScopeItem = Java.loadClass('net.minecraft.world.entity.item.ItemEntity')
const ScopeBox = Java.loadClass('net.minecraft.world.phys.AABB')
const ScopeRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const ScopeUid = Java.loadClass('java.util.UUID')
const ScopeTeams = Java.loadClass('dev.ftb.mods.ftbteams.api.FTBTeamsAPI')
const ScopeClaims = Java.loadClass('dev.ftb.mods.ftbchunks.api.FTBChunksAPI')
const ScopeDimPos = Java.loadClass('dev.ftb.mods.ftblibrary.math.ChunkDimPos')
const ScopeColor = Java.loadClass('dev.ftb.mods.ftblibrary.icon.Color4I')
const scopeCenter = new ScopeChunk(96, 0)
const scopeOutside = new ScopeChunk(104, 0)
const scopeOwner = ScopeUid.fromString('12340000-0000-4000-8000-000000000103')
const scopeHopperPos = new ScopePos(1540, 200, 4)
const scopeOutsidePos = new ScopePos(1668, 200, 4)
const scopePayerPos = new ScopePos(1544, 200, 4)
const scopeMarker = new ScopePos(1547, 200, 4)
let scopePhase = 'setup'
let scopeTick = 0
let scopeHopper = null
let scopeBoundary = null
let scopeUnrelated = null
let scopePayer = null
let scopeTrackedItem = null
let scopeLease = null
let scopeOutsideLease = null
let scopeCoordinator = null
let scopeSelected = null
let scopeOther = null
let scopeBefore = 0

function scopeCheck(condition, detail) {
    if (!condition) throw new Error(detail)
}
function scopeAsk(level, joules, includeUnselected) {
    scopePayer.getEnergyContainer().setEnergy(joules)
    var payments = new ScopeArray()
    if (includeUnselected) payments.add(new ScopePayment(scopePayer, new ScopeChunk(97, 0)))
    payments.add(new ScopePayment(scopePayer, scopeCenter))
    Scope.requestNextTick(level, payments)
}
function scopeExpect(level, status, debit) {
    var receipt = Scope.lastReceipt(level)
    scopeCheck(receipt !== null && String(receipt.result()) === status && receipt.chargedJoules() === debit,
               'Expected ' + status + ' and debit ' + debit + ', got ' + receipt)
    return receipt
}
function scopeFill() {
    scopeHopper.setItem(0, new ScopeStack(ScopeItems.COBBLESTONE, 64))
    scopeBoundary.setItem(0, new ScopeStack(ScopeItems.COBBLESTONE, 64))
    scopeUnrelated.setItem(0, new ScopeStack(ScopeItems.COBBLESTONE, 64))
}
function scopeRemaining(tile) {
    return tile.getItem(0).getCount()
}

ServerEvents.tick(event => {
    if (scopePhase === 'done' || scopePhase === 'failed') return
    try {
        var level = event.server.overworld()
        var cache = level.getChunkSource()
        if (scopePhase === 'setup') {
            if (cache.getChunkNow(96, 0) === null || cache.getChunkNow(104, 0) === null) return
            if (String(ScopeRegistry.BLOCK.getKey(level.getBlockState(scopeMarker).getBlock())) !== 'minecraft:gold_block') return
            scopeHopper = level.getBlockEntity(scopeHopperPos)
            scopeBoundary = level.getBlockEntity(new ScopePos(1537, 200, 4))
            scopeUnrelated = level.getBlockEntity(scopeOutsidePos)
            scopePayer = level.getBlockEntity(scopePayerPos)
            var tracked = level.getEntitiesOfClass(ScopeItem, new ScopeBox(1546, 200, 5, 1550, 204, 10))
            scopeCheck(scopeHopper !== null && scopeBoundary !== null && scopeUnrelated !== null &&
                       scopePayer !== null && tracked.size() === 1, 'Expected three hoppers, an item and a payer')
            scopeTrackedItem = tracked.get(0)
            scopePayer.getSecurity().setOwnerUUID(scopeOwner)
            var team = ScopePolicy.ownerTeam(scopePayer).orElseThrow()
            scopeCoordinator = new ScopeResidency(event.server, new ScopeLimits(25, 9, 4, 0, 3, 10))
            scopeCoordinator.register(scopePayer, String(team.getTeamId()))
            scopeLease = new ScopeLease(level, 0)
            scopeOutsideLease = new ScopeLease(level, 1)
            scopeSelected = new ScopeArray()
            scopeSelected.add(scopeCenter)
            scopeOther = new ScopeArray()
            scopeOther.add(scopeOutside)
            scopePhase = 'idle'
            console.info('ATMX_SCOPE_READY staged native machinery, boundary controls and item')
        }
        if (scopePhase !== 'release') {
            scopeLease.renew(scopeSelected)
            scopeOutsideLease.renew(scopeOther)
        }
        if (scopePhase === 'idle') {
            if (!level.getForcedChunks().isEmpty() || ++scopeTick < 350) return
            scopeCheck(!level.shouldTickBlocksAt(scopeHopperPos) && !level.isPositionEntityTicking(scopeHopperPos),
                       'The selected fixture must have data residency only')
            scopeFill()
            scopeBefore = scopeTrackedItem.getAge()
            scopeAsk(level, 12499)
            scopePhase = 'unfunded'
        } else if (scopePhase === 'unfunded') {
            scopeExpect(level, 'POWER', 0)
            scopeCheck(scopePayer.getEnergyContainer().getEnergy() === 12499 && scopeRemaining(scopeHopper) === 64,
                       'A denied request changed energy or moved inventory')
            console.info('ATMX_SCOPE_UNFUNDED ' + JSON.stringify({moved: 0, joules: 0}))
            scopeTick = 0
            scopeAsk(level, 12500, true)
            scopePhase = 'idle-billed'
        } else if (scopePhase === 'idle-billed') {
            var receipt = scopeExpect(level, 'ADMITTED', 12500)
            scopeCheck(receipt.machines() === 1 && scopePayer.getEnergyContainer().getEnergy() === 0 &&
                       !level.shouldTickBlocksAt(scopeHopperPos) && !level.isPositionEntityTicking(scopeHopperPos),
                       'Expected exactly one compatible machine without native block or entity eligibility')
            scopeCheck(scopeTrackedItem.getAge() === scopeBefore && scopeRemaining(scopeBoundary) === 64 &&
                       scopeRemaining(scopeUnrelated) === 64, 'The scoped pass processed unrelated work')
            if (++scopeTick < 16) {
                scopeAsk(level, 12500, true)
                return
            }
            scopeBefore = scopeRemaining(scopeHopper)
            scopeCheck(scopeBefore === 62, 'The native hopper should move twice in sixteen paid ticks, found ' + scopeBefore)
            console.info('ATMX_SCOPE_DORMANT ' + JSON.stringify({
                ticks: 16, moved: 2, joules: 200000, unrelatedMoved: 0, edgeMoved: 0, entityAgeDelta: 0, skippedUnselectedRequests: 16
            }))
            scopeTick = 0
            scopePhase = 'no-grace'
        } else if (scopePhase === 'no-grace') {
            scopeCheck(scopeRemaining(scopeHopper) === scopeBefore && scopeRemaining(scopeUnrelated) === 64,
                       'Machinery continued after the final paid tick')
            if (++scopeTick < 16) return
            console.info('ATMX_SCOPE_NO_GRACE ' + JSON.stringify({ticks: 16, moved: 0}))
            scopeCheck(level.setChunkForced(104, 0, true), 'Could not make the dimension independently awake')
            scopeFill()
            scopeAsk(level, 12500)
            scopeTick = 0
            scopePhase = 'awake-billed'
        } else if (scopePhase === 'awake-billed') {
            scopeExpect(level, 'ADMITTED', 12500)
            scopeCheck(!level.shouldTickBlocksAt(scopeHopperPos) && scopeRemaining(scopeBoundary) === 64,
                       'The selected chunk or boundary became independently ticking')
            if (++scopeTick < 16) {
                scopeAsk(level, 12500)
                return
            }
            scopeCheck(scopeRemaining(scopeHopper) === 62 && scopeRemaining(scopeUnrelated) < 64,
                        'Expected paid and independently active hoppers to each move normally')
            console.info('ATMX_SCOPE_AWAKE ' + JSON.stringify({
                ticks: 16, paidMoved: 2, naturallyMoved: 64 - scopeRemaining(scopeUnrelated), joules: 200000
            }))
            scopeCheck(level.setChunkForced(96, 0, true), 'Could not make the selected chunk naturally ticking')
            scopeTick = 0
            scopePhase = 'wait-natural'
        } else if (scopePhase === 'wait-natural') {
            if (!level.shouldTickBlocksAt(scopeHopperPos)) {
                if (++scopeTick > 100) throw new Error('The target never became naturally block ticking')
                return
            }
            scopeAsk(level, 12500)
            scopePhase = 'natural'
        } else if (scopePhase === 'natural') {
            scopeExpect(level, 'NATURAL', 0)
            scopeCheck(scopePayer.getEnergyContainer().getEnergy() === 12500, 'Native work charged supplemental FE')
            console.info('ATMX_SCOPE_NATURAL ' + JSON.stringify({joules: 0}))
            var source = event.server.createCommandSourceStack()
            var foreign = ScopeTeams.api().getManager().createServerTeam(source, 'ATMXScopedForeign', 'Fixture claim boundary', ScopeColor.WHITE)
            var claim = ScopeClaims.api().getManager().getOrCreateData(foreign).claim(source, new ScopeDimPos(level, scopeHopperPos), false)
            scopeCheck(claim.isSuccess(), 'Could not create the isolated foreign claim')
            scopeAsk(level, 12500)
            scopePhase = 'foreign'
        } else if (scopePhase === 'foreign') {
            scopeExpect(level, 'FOREIGN_CLAIM', 0)
            scopeCheck(scopePayer.getEnergyContainer().getEnergy() === 12500, 'A foreign claim caused a charge')
            console.info('ATMX_SCOPE_FOREIGN ' + JSON.stringify({joules: 0}))
            level.setChunkForced(96, 0, false)
            level.setChunkForced(104, 0, false)
            scopeLease.close()
            scopeOutsideLease.close()
            scopeCoordinator.close()
            scopeCoordinator = null
            scopeTick = 0
            scopePhase = 'release'
        } else if (scopePhase === 'release') {
            if (cache.getChunkNow(96, 0) === null && cache.getChunkNow(104, 0) === null) {
                console.info('ATMX_SCOPE_PASS scoped native hopper work, exact billing, distinct natural work and release')
                scopePhase = 'done'
            } else if (++scopeTick > 100) throw new Error('The fixture leases did not release')
        }
    } catch (error) {
        scopePhase = 'failed'
        console.error('ATMX_SCOPE_FAIL ' + error)
        if (scopeLease !== null) scopeLease.close()
        if (scopeOutsideLease !== null) scopeOutsideLease.close()
        if (scopeCoordinator !== null) scopeCoordinator.close()
    }
})
