// Disposable witness for two independent expiring native region leases.
const AtmxLease = Java.loadClass('atm10expanded.activity.NativeRegionLease')
const AtmxLeaseChunk = Java.loadClass('net.minecraft.world.level.ChunkPos')
const AtmxLeasePos = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxLeaseList = Java.loadClass('java.util.ArrayList')
const atmxLeaseX = 96
const atmxLeaseZ = 0
let atmxLeaseFirst = null
let atmxLeaseSecond = null
let atmxLeaseSelection = null
let atmxLeasePhase = 'prepare'
let atmxLeaseTicks = 0

function atmxLeaseSnapshot(level) {
    var source = level.getChunkSource()
    var snapshot = {resident: 0, block: 0, entities: 0}
    for (var x = -2; x <= 2; x++) {
        for (var z = -2; z <= 2; z++) {
            var chunkX = atmxLeaseX + x
            var chunkZ = atmxLeaseZ + z
            var pos = new AtmxLeasePos(chunkX * 16, 200, chunkZ * 16)
            if (source.getChunkNow(chunkX, chunkZ) != null) snapshot.resident++
            if (level.shouldTickBlocksAt(pos)) snapshot.block++
            if (level.isPositionEntityTicking(pos)) snapshot.entities++
        }
    }
    return snapshot
}

ServerEvents.tick(event => {
    if (atmxLeasePhase === 'done' || atmxLeasePhase === 'failed') return
    try {
        var level = event.server.overworld()
        if (atmxLeasePhase === 'prepare') {
            var initially = atmxLeaseSnapshot(level)
            if (initially.resident !== 0 || initially.block !== 0 || initially.entities !== 0)
                throw new Error('The witness area was initially active')
            atmxLeaseSelection = new AtmxLeaseList()
            atmxLeaseSelection.add(new AtmxLeaseChunk(atmxLeaseX, atmxLeaseZ))
            atmxLeaseFirst = new AtmxLease(level, 2)
            atmxLeaseSecond = new AtmxLease(level, 2)
            atmxLeasePhase = 'renew'
        }
        atmxLeaseTicks++
        if (atmxLeasePhase === 'renew') {
            atmxLeaseFirst.renew(atmxLeaseSelection)
            atmxLeaseSecond.renew(atmxLeaseSelection)
            var powered = atmxLeaseSnapshot(level)
            if (powered.resident === 25) {
                console.info('ATMX_LEASE_RENEWED ' + JSON.stringify(powered))
                atmxLeaseFirst.close()
                atmxLeasePhase = 'shared'
                atmxLeaseTicks = 0
            } else if (atmxLeaseTicks > 240) {
                throw new Error('The test area did not finish loading: ' + JSON.stringify(powered))
            }
        } else if (atmxLeasePhase === 'shared') {
            atmxLeaseSecond.renew(atmxLeaseSelection)
            if (atmxLeaseTicks === 10) {
                var shared = atmxLeaseSnapshot(level)
                if (shared.resident !== 25) throw new Error('Removing one lease removed shared coverage')
                console.info('ATMX_LEASE_SHARED ' + JSON.stringify(shared))
                atmxLeasePhase = 'expire'
                atmxLeaseTicks = 0
            }
        } else if (atmxLeasePhase === 'expire') {
            var expired = atmxLeaseSnapshot(level)
            if (expired.resident === 0 && expired.block === 0 && expired.entities === 0) {
                if (atmxLeaseTicks < 40) throw new Error('The remaining lease stopped before native expiry')
                console.info('ATMX_LEASE_EXPIRED ' + JSON.stringify({ticks: atmxLeaseTicks, footprint: expired}))
                atmxLeaseSecond.close()
                console.info('ATMX_LEASE_PASS: renewal, independent close, and native expiry')
                atmxLeasePhase = 'done'
            } else if (atmxLeaseTicks > 140) {
                throw new Error('Native lease residency did not expire: ' + JSON.stringify(expired))
            }
        }
    } catch (error) {
        atmxLeasePhase = 'failed'
        console.error('ATMX_LEASE_FAIL: ' + error)
        if (atmxLeaseFirst != null) atmxLeaseFirst.close()
        if (atmxLeaseSecond != null) atmxLeaseSecond.close()
    }
})
