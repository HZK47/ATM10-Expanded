// Private witness for billed data residency, overlapping stabilizers and native isolation.
const AtmxActivity = Java.loadClass('atm10expanded.activity.PoweredResidency')
const AtmxLimits = Java.loadClass('atm10expanded.activity.AdmissionPlanner$Limits')
const AtmxPermission = Java.loadClass('atm10expanded.activity.PoweredResidency$Permission')
const AtmxBlockPos = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxChunkPos = Java.loadClass('net.minecraft.world.level.ChunkPos')
const AtmxRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const AtmxList = Java.loadClass('java.util.ArrayList')
const AtmxSet = Java.loadClass('java.util.HashSet')
const AtmxLive = Java.loadClass('atm10expanded.activity.LiveResidencyPolicy')
const AtmxTeams = Java.loadClass('dev.ftb.mods.ftbteams.api.FTBTeamsAPI')
const AtmxClaims = Java.loadClass('dev.ftb.mods.ftbchunks.api.FTBChunksAPI')
const AtmxColor = Java.loadClass('dev.ftb.mods.ftblibrary.icon.Color4I')
const AtmxChunkDim = Java.loadClass('dev.ftb.mods.ftblibrary.math.ChunkDimPos')
const atmxTileA = new AtmxBlockPos(1040, 200, 0)
const atmxTileB = new AtmxBlockPos(1042, 200, 0)
const atmxControl = new AtmxBlockPos(1028, 200, 0)
const atmxMarker = new AtmxBlockPos(1025, 200, 0)
const atmxTarget = new AtmxChunkPos(67, 0)
const atmxOverQuota = new AtmxChunkPos(67, 1)
let atmxCoordinator = null
let atmxA = null
let atmxB = null
let atmxUnmanaged = null
let atmxHome = null
let atmxRemote = null
let atmxQuotaKey = null
let atmxStage = 'boot'
let atmxTicks = 0
let atmxPaid = 0
let atmxPending = 0
let atmxPaidA = 0
let atmxPaidB = 0
let atmxVanilla = false

function atmxRequire(condition, why) {
    if (!condition) throw new Error(why)
}

function atmxSnapshot(level) {
    var cache = level.getChunkSource()
    var pos = new AtmxBlockPos(atmxTarget.x * 16, 200, atmxTarget.z * 16)
    return {
        resident: cache.getChunkNow(atmxTarget.x, atmxTarget.z) !== null,
        block: level.shouldTickBlocksAt(pos),
        entity: level.isPositionEntityTicking(pos)
    }
}

function atmxOutcome(result, name, center) {
    var iter = result.plan().decisions().iterator()
    while (iter.hasNext()) {
        var decision = iter.next()
        if (decision.request().center().equals(center || atmxRemote) && String(decision.outcome()) === name) return true
    }
    return false
}

ServerEvents.tick(event => {
    if (atmxStage === 'done' || atmxStage === 'failed') return
    try {
        var level = event.server.overworld()
        if (atmxStage === 'boot') {
            if (level.getChunkSource().getChunkNow(64, 0) === null) return
            if (String(AtmxRegistry.BLOCK.getKey(level.getBlockState(atmxMarker).getBlock())) !== 'minecraft:gold_block') return
            atmxA = level.getBlockEntity(atmxTileA)
            atmxB = level.getBlockEntity(atmxTileB)
            atmxUnmanaged = level.getBlockEntity(atmxControl)
            atmxRequire(atmxA !== null && atmxB !== null && atmxUnmanaged !== null, 'Expected three real stabilizers')
            atmxA.toggleChunkLoadingAt(4, 2)
            atmxB.toggleChunkLoadingAt(4, 2)
            atmxB.toggleChunkLoadingAt(4, 3)
            atmxRequire(atmxA.getChunkSet().contains(atmxTarget) && atmxB.getChunkSet().contains(atmxTarget),
                        'The existing stabilizer selection did not contain the target')
            atmxCoordinator = new AtmxActivity(event.server, new AtmxLimits(1, 9, 4, 0, 1, 5))
            atmxCoordinator.register(atmxA, 'first')
            atmxCoordinator.register(atmxB, 'second')
            atmxA.getEnergyContainer().setEnergy(40000)
            atmxB.getEnergyContainer().setEnergy(40000)
            atmxUnmanaged.getEnergyContainer().setEnergy(40000)
            atmxHome = AtmxActivity.key(level, new AtmxChunkPos(65, 0))
            atmxRemote = AtmxActivity.key(level, atmxTarget)
            atmxQuotaKey = AtmxActivity.key(level, atmxOverQuota)
            atmxRequire(!AtmxLive.ownerTeam(atmxUnmanaged).isPresent(), 'An unowned controller resolved to a team')
            var unownedDenied = false
            try {
                atmxCoordinator.registerOwned(atmxUnmanaged)
            } catch (ex) {
                unownedDenied = String(ex).includes('A known FTB owner team')
            }
            atmxRequire(unownedDenied && !AtmxActivity.manages(atmxUnmanaged), 'Unowned device entered managed mode')
            atmxRequire(!AtmxLive.isNaturallyTracked(level, atmxTarget), 'The empty server supplied player coverage')
            var source = event.server.createCommandSourceStack()
            var manager = AtmxTeams.api().getManager()
            var claims = AtmxClaims.api().getManager()
            var teamA = manager.createServerTeam(source, 'ATMXWitnessA', 'Disposable test claim', AtmxColor.WHITE)
            var teamB = manager.createServerTeam(source, 'ATMXWitnessB', 'Disposable test claim', AtmxColor.WHITE)
            var homeA = new AtmxChunkPos(80, 0)
            var homeB = new AtmxChunkPos(81, 0)
            var neutral = new AtmxChunkPos(82, 0)
            var claimA = claims.getOrCreateData(teamA).claim(source, new AtmxChunkDim(level, new AtmxBlockPos(1280, 200, 0)), false)
            var claimB = claims.getOrCreateData(teamB).claim(source, new AtmxChunkDim(level, new AtmxBlockPos(1296, 200, 0)), false)
            atmxRequire(claimA.isSuccess() && claimB.isSuccess(), 'Native FTB claims could not be assigned in the witness')
            var testedCells = new AtmxSet()
            testedCells.add(homeA)
            testedCells.add(homeB)
            testedCells.add(neutral)
            var allowed = AtmxLive.allowedSelection(level, teamA, testedCells)
            atmxRequire(allowed.size() === 2 && allowed.contains(homeA) && allowed.contains(neutral) && !allowed.contains(homeB),
                        'Foreign claims were admitted or the allowance dropped permitted cells')
            var owned = atmxCoordinator.tickOwned()
            atmxRequire(atmxOutcome(owned, 'DENIED') && owned.chargedJoules().isEmpty() && owned.plan().artificial().isEmpty(),
                        'The live coordinator accepted an unowned controller or used power')
            console.info('ATMX_POWERED_RESIDENCY_AUTHORITY: unowned denied, own claim and wilderness accepted, foreign claim denied, empty player coverage')
            atmxStage = 'native-suppression'
        }
        atmxTicks++
        if (atmxStage === 'native-suppression') {
            atmxRequire(atmxA.getEnergyContainer().getEnergy() === 40000
                        && atmxB.getEnergyContainer().getEnergy() === 40000
                        && !atmxA.getActive() && !atmxB.getActive(),
                        'A managed stabilizer still used its legacy energy or ticket path')
            if (atmxUnmanaged.getActive() && atmxUnmanaged.getEnergyContainer().getEnergy() <= 30000) {
                atmxVanilla = true
                console.info('ATMX_POWERED_RESIDENCY_LEGACY: managed buffers stayed unchanged as unmanaged native billing continued')
                atmxStage = 'wait-bootstrap'
                atmxTicks = 0
            }
            if (atmxTicks > 100) throw new Error('Unmanaged native billing witness did not start')
            return
        }
        if (atmxStage === 'wait-bootstrap') {
            if (atmxSnapshot(level).resident) {
                if (atmxTicks > 100) throw new Error('The setup ticket kept the remote selection resident')
                return
            }
            atmxStage = 'activate'
            atmxTicks = 0
        }
        var natural = new AtmxSet()
        natural.add(atmxHome)
        if (atmxStage === 'natural') natural.add(atmxRemote)
        var allow = atmxStage !== 'revoked'
        var permissions = new AtmxList()
        permissions.add(new AtmxPermission(atmxA, allow, true))
        permissions.add(new AtmxPermission(atmxB, allow, true))
        var energyA = atmxA.getEnergyContainer()
        var energyB = atmxB.getEnergyContainer()
        var beforeA = energyA.getEnergy()
        var beforeB = energyB.getEnergy()
        var result = atmxCoordinator.tick(permissions, natural)
        var snap = atmxSnapshot(level)
        var paidA = beforeA - energyA.getEnergy()
        var paidB = beforeB - energyB.getEnergy()
        var total = paidA + paidB
        atmxRequire(result.chargedJoules().size() === (total === 0 ? 0 : 1), 'Debit recorded for unexpected sources')
        atmxRequire(!snap.block && !snap.entity, 'The data lease upgraded the target to ticking')
        if (atmxUnmanaged.getActive() && atmxUnmanaged.getEnergyContainer().getEnergy() < 40000) atmxVanilla = true

        if (atmxStage === 'activate' || atmxStage === 'reactivate') {
            atmxRequire(atmxOutcome(result, 'ADMITTED') && atmxOutcome(result, 'SHARED'), 'Overlap was admitted more than once')
            atmxRequire(result.plan().artificial().size() === 1 && result.plan().requested().size() === 1,
                        'Overlap generated multiple residency reservations')
            if (atmxStage === 'activate') atmxRequire(atmxOutcome(result, 'QUOTA', atmxQuotaKey)
                        && level.getChunkSource().getChunkNow(atmxOverQuota.x, atmxOverQuota.z) === null,
                        'The extra selection bypassed the one-chunk quota')
            if (result.loading().contains(atmxRemote)) {
                atmxPending++
                atmxRequire(total === 0 && !snap.resident, 'A pending chunk was charged before residency')
            } else {
                atmxRequire(snap.resident && total === 250, 'One ready chunk must be charged exactly 250 Joules at 2.5 J/FE')
                atmxPaid++
                atmxPaidA += paidA
                atmxPaidB += paidB
                if (atmxStage === 'activate' && atmxPaid === 6) {
                    atmxRequire(atmxPaidA > 0 && atmxPaidB > 0 && atmxVanilla, 'Paying fairness or unmanaged native billing missing')
                    console.info('ATMX_POWERED_RESIDENCY_BILLING ' + JSON.stringify({
                        paidA: atmxPaidA, paidB: atmxPaidB, chargedTicks: atmxPaid, unpaidPendingTicks: atmxPending,
                        unmanagedNativeBilling: atmxVanilla, overQuotaStayedUnloaded: true, footprint: snap
                    }))
                    atmxB.toggleChunkLoadingAt(4, 3)
                    atmxStage = 'natural'
                    atmxTicks = 0
                } else if (atmxStage === 'reactivate') {
                    energyA.setEnergy(0)
                    energyB.setEnergy(0)
                    atmxStage = 'depleted'
                    atmxTicks = 0
                }
            }
        } else if (atmxStage === 'natural') {
            atmxRequire(atmxOutcome(result, 'NATURAL') && result.plan().artificial().isEmpty() && total === 0,
                        'Supplied natural coverage retained a lease or debit')
            if (!snap.resident) {
                console.info('ATMX_POWERED_RESIDENCY_NATURAL synthetic natural coverage released the lease and stopped payment')
                atmxStage = 'reactivate'
                atmxTicks = 0
            }
        } else if (atmxStage === 'depleted') {
            atmxRequire(atmxOutcome(result, 'POWER') && result.plan().artificial().isEmpty() && total === 0,
                        'A depleted source renewed activity')
            if (!snap.resident) {
                console.info('ATMX_POWERED_RESIDENCY_DEPLETED ' + JSON.stringify({ticks: atmxTicks, footprint: snap}))
                energyA.setEnergy(40000)
                energyB.setEnergy(40000)
                atmxStage = 'revoked'
                atmxTicks = 0
            }
        } else if (atmxStage === 'revoked') {
            atmxRequire(atmxOutcome(result, 'DENIED') && !snap.resident && total === 0,
                        'Revoked authorization restored residency or billed the source')
            if (atmxTicks === 3) {
                atmxCoordinator.close()
                atmxStage = 'done'
                console.info('ATMX_POWERED_RESIDENCY_PASS: overlap, native billing, quota, natural, depletion and revocation')
            }
        }
        if (atmxTicks > 150) throw new Error('Witness timed out in stage ' + atmxStage + ': ' + JSON.stringify(snap))
    } catch (error) {
        atmxStage = 'failed'
        console.error('ATMX_POWERED_RESIDENCY_FAIL: ' + error)
        if (atmxCoordinator !== null) atmxCoordinator.close()
    }
})
