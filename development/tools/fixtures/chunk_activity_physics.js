// Compare actual remote processing with no authenticated players and bounded fixture tickets.
const AtmxLease = Java.loadClass('atm10expanded.activity.NativeRegionLease')
const AtmxChunkPos = Java.loadClass('net.minecraft.world.level.ChunkPos')
const AtmxBlockPos = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxItems = Java.loadClass('net.minecraft.world.item.Items')
const AtmxItemStack = Java.loadClass('net.minecraft.world.item.ItemStack')
const AtmxItem = Java.loadClass('net.minecraft.world.entity.item.ItemEntity')
const AtmxAabb = Java.loadClass('net.minecraft.world.phys.AABB')
const AtmxRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const AtmxList = Java.loadClass('java.util.ArrayList')
const atmxProfiles = [
    {label: 'ordinary_radius_0', radius: 0, x: 1536},
    {label: 'ordinary_radius_1', radius: 1, x: 1664},
    {label: 'ordinary_radius_2', radius: 2, x: 1792}
]
const atmxNative = {label: 'mekanism_native', x: 1792}
const atmxOther = {label: 'unrelated_ordinary_radius_1', x: 1920, radius: 1}
let atmxPhase = 'setup'
let atmxForced = false
let atmxKeepAwake = false
let atmxSamples = atmxProfiles
let atmxTicks = 0
let atmxMachine = null

function atmxProbePos(probe, offset, y, z) {
    return new AtmxBlockPos(probe.x + offset, y, z)
}

function atmxResident(level, probe) {
    return level.getChunkSource().getChunkNow(probe.x >> 4, 0) !== null
}

function atmxForceIndex(level, probe) {
    var position = new AtmxChunkPos(probe.x >> 4, 0)
    return level.getChunkSource().chunkMap.getDistanceManager().shouldForceTicks(position.toLong())
}

function atmxMarker(level, probe) {
    if (!atmxResident(level, probe)) return ''
    return String(AtmxRegistry.BLOCK.getKey(level.getBlockState(atmxProbePos(probe, 2, 200, 1)).getBlock()))
}

function atmxRead(level, probe) {
    if (!atmxResident(level, probe)) return {resident: false}
    var hopper = level.getBlockEntity(atmxProbePos(probe, 0, 200, 0))
    var pos = atmxProbePos(probe, 4, 200, 0)
    return {resident: true, block: level.shouldTickBlocksAt(pos), entities: level.isPositionEntityTicking(pos),
            hopper: hopper.getItem(0).getCount(), lit: String(level.getBlockState(pos)).includes('lit=true'),
            itemAge: probe.item.getAge(), itemRemoved: probe.item.isRemoved()}
}

function atmxStart(server, level, probe) {
    if (!atmxResident(level, probe)) throw new Error('Expected a resident native sample ' + probe.label)
    var hopper = level.getBlockEntity(atmxProbePos(probe, 0, 200, 0))
    hopper.setItem(0, new AtmxItemStack(AtmxItems.COBBLESTONE, 64))
    var source = server.createCommandSourceStack().withSuppressedOutput()
    var commands = server.getCommands()
    var set = 'execute in minecraft:overworld run setblock '
    var lamp = (probe.x + 4) + ' 200 0 '
    var neighbor = (probe.x + 5) + ' 200 0 '
    commands.performPrefixedCommand(source, set + lamp + 'minecraft:redstone_lamp[lit=true]')
    commands.performPrefixedCommand(source, set + neighbor + 'minecraft:redstone_block')
    commands.performPrefixedCommand(source, set + neighbor + 'minecraft:air')
    probe.before = atmxRead(level, probe)
    if (!probe.before.lit || probe.before.hopper !== 64) throw new Error('Fixture did not prime the scheduled block and hopper')
}

function atmxFindItem(level, probe) {
    var items = level.getEntitiesOfClass(AtmxItem,
        new AtmxAabb(probe.x + 5, 199, 2, probe.x + 9, 205, 6))
    if (items.size() !== 1) throw new Error('Expected exactly one sample item at ' + probe.label + ', saw ' + items.size())
    probe.item = items.get(0)
}

ServerEvents.tick(event => {
    if (atmxPhase === 'done' || atmxPhase === 'failed') return
    try {
        var level = event.server.overworld()
        if (atmxPhase === 'setup') {
            var fixture = atmxMarker(level, atmxProfiles[0])
            if (fixture !== 'minecraft:gold_block' && fixture !== 'minecraft:lapis_block'
                && fixture !== 'minecraft:diamond_block') return
            atmxForced = fixture === 'minecraft:lapis_block'
            atmxKeepAwake = fixture === 'minecraft:diamond_block'
            if (atmxKeepAwake) atmxSamples = atmxProfiles.concat([atmxOther])
            atmxSamples.forEach(probe => {
                atmxFindItem(level, probe)
                if (atmxForced) probe.label = 'forced_radius_' + probe.radius
                if (atmxKeepAwake && probe !== atmxOther) probe.label = 'awake_radius_' + probe.radius
                probe.lease = new AtmxLease(level, probe.radius, atmxForced)
                probe.selection = new AtmxList()
                probe.selection.add(new AtmxChunkPos(probe.x >> 4, 0))
                probe.lease.renew(probe.selection)
            })
            atmxPhase = 'plain'
            atmxTicks = 0
            console.info('ATMX_PHYSICAL_SETUP: ordinary profiles armed')
        }
        if (atmxPhase === 'plain') {
            atmxSamples.forEach(probe => probe.lease.renew(probe.selection))
            if (atmxKeepAwake) level.resetEmptyTime()
            if (!level.getForcedChunks().isEmpty()) return
            atmxTicks++
            if (atmxTicks === 10 || atmxTicks === 330) {
                atmxSamples.forEach(probe => atmxStart(event.server, level, probe))
            } else if (atmxTicks === 50 || atmxTicks === 370) {
                var report = atmxSamples.map(probe => ({label: probe.label, before: probe.before, after: atmxRead(level, probe)}))
                console.info((atmxTicks === 50 ? 'ATMX_PHYSICAL_EARLY ' : 'ATMX_PHYSICAL_LATE ') + JSON.stringify(report))
                if (atmxTicks === 370) {
                    if (atmxForced || atmxKeepAwake) {
                        atmxProfiles[0].lease.close()
                        atmxProfiles[2].lease.close()
                        atmxPhase = 'forced-single'
                        atmxTicks = 0
                    } else {
                        atmxProfiles.forEach(probe => probe.lease.close())
                        atmxPhase = 'native-setup'
                        console.info('ATMX_PHYSICAL_PLAIN_DONE: ordinary profile leases closed')
                    }
                }
            }
        } else if (atmxPhase === 'forced-single') {
            var probe = atmxProfiles[1]
            probe.lease.renew(probe.selection)
            if (atmxKeepAwake) {
                atmxOther.lease.renew(atmxOther.selection)
                level.resetEmptyTime()
            }
            atmxTicks++
            if (atmxTicks === 330) {
                if (atmxResident(level, atmxProfiles[0]) || atmxResident(level, atmxProfiles[2])) {
                    throw new Error('An explicitly closed ticking profile remains resident')
                }
                atmxStart(event.server, level, probe)
                if (atmxKeepAwake) atmxStart(event.server, level, atmxOther)
            }
            if (atmxTicks === 370) {
                console.info('ATMX_PHYSICAL_FORCED_SINGLE ' + JSON.stringify({
                    label: probe.label, before: probe.before, after: atmxRead(level, probe)
                }))
                if (atmxKeepAwake) {
                    console.info('ATMX_PHYSICAL_UNRELATED ' + JSON.stringify({
                        label: atmxOther.label, before: atmxOther.before, after: atmxRead(level, atmxOther)
                    }))
                    atmxPhase = 'awake-release'
                } else {
                    atmxPhase = 'forced-expiry'
                }
                atmxTicks = 0
            }
        } else if (atmxPhase === 'awake-release') {
            atmxTicks++
            atmxOther.lease.renew(atmxOther.selection)
            if (atmxTicks === 130) {
                if (atmxResident(level, atmxProfiles[1])) throw new Error('Primary awake lease failed to expire')
                console.info('ATMX_PHYSICAL_AWAKE_RELEASE: the managed cell unloaded and the unrelated test ticket was still renewed')
            }
            if (atmxTicks === 330) atmxStart(event.server, level, atmxOther)
            if (atmxTicks === 370) {
                console.info('ATMX_PHYSICAL_AFTER_IDLE ' + JSON.stringify({
                    label: atmxOther.label, before: atmxOther.before, after: atmxRead(level, atmxOther)
                }))
                atmxOther.lease.close()
                console.info('ATMX_PHYSICAL_PASS: dimension wake effect and idle recovery measured')
                atmxPhase = 'done'
            }
        } else if (atmxPhase === 'forced-expiry') {
            atmxTicks++
            var remaining = atmxProfiles[1]
            if (!atmxResident(level, remaining)) {
                if (atmxTicks < 40) throw new Error('Ticking profile expired before the native ticket timeout')
                var indexedAfterExpiry = atmxForceIndex(level, remaining)
                remaining.lease.close()
                var indexedAfterClose = atmxForceIndex(level, remaining)
                console.info('ATMX_PHYSICAL_FORCED_RELEASE ' + JSON.stringify({
                    ticks: atmxTicks, resident: false, indexedAfterExpiry: indexedAfterExpiry, indexedAfterClose: indexedAfterClose
                }))
                if (indexedAfterClose) throw new Error('Explicit close left the auxiliary native force flag behind')
                console.info('ATMX_PHYSICAL_PASS: explicitly ticking profiles measured and residual force index verified')
                atmxPhase = 'done'
            } else if (atmxTicks > 140) {
                console.info('ATMX_PHYSICAL_FORCED_RELEASE ' + JSON.stringify({ticks: atmxTicks, resident: true}))
                throw new Error('Ticking profile remained resident after the native timeout')
            }
        } else if (atmxPhase === 'native-setup') {
            if (atmxMarker(level, atmxNative) !== 'minecraft:emerald_block') return
            atmxFindItem(level, atmxNative)
            atmxMachine = level.getBlockEntity(atmxProbePos(atmxNative, 10, 200, 0))
            if (atmxMachine === null) throw new Error('Expected a real native stabilizer')
            atmxMachine.getEnergyContainer().setEnergy(40000)
            atmxPhase = 'native-warm'
            atmxTicks = 0
        } else if (atmxPhase === 'native-warm') {
            var buffer = atmxMachine.getEnergyContainer()
            if (atmxMachine.getActive() && buffer.getEnergy() < 40000) {
                atmxPhase = 'native-measure'
                atmxTicks = 0
                console.info('ATMX_PHYSICAL_NATIVE_READY: native stabilizer paid for its ticket')
            } else if (++atmxTicks > 120) {
                throw new Error('Native stabilizer did not activate during bootstrap')
            }
            buffer.setEnergy(40000)
        } else if (atmxPhase === 'native-measure') {
            if (!atmxResident(level, atmxNative)) throw new Error('Native stabilizer did not retain its sample')
            atmxMachine.getEnergyContainer().setEnergy(40000)
            if (!level.getForcedChunks().isEmpty()) return
            atmxTicks++
            if (atmxTicks === 330) atmxStart(event.server, level, atmxNative)
            if (atmxTicks === 370) {
                console.info('ATMX_PHYSICAL_NATIVE_LATE ' + JSON.stringify({label: atmxNative.label,
                    before: atmxNative.before, after: atmxRead(level, atmxNative)}))
                atmxMachine.getEnergyContainer().setEnergy(0)
                atmxPhase = 'native-release'
                atmxTicks = 0
            }
        } else if (atmxPhase === 'native-release') {
            atmxTicks++
            if (!atmxResident(level, atmxNative)) {
                console.info('ATMX_PHYSICAL_PASS: measured ordinary and native processing and verified native release')
                atmxPhase = 'done'
            } else if (atmxTicks > 120) {
                throw new Error('Native stabilizer failed to release its footprint after power loss')
            }
        }
    } catch (error) {
        atmxPhase = 'failed'
        console.error('ATMX_PHYSICAL_FAIL: ' + error)
        atmxSamples.forEach(probe => { if (probe.lease) probe.lease.close() })
        if (atmxMachine !== null) atmxMachine.getEnergyContainer().setEnergy(0)
    }
})
