// Disposable fixture for server events, persisted mode and native fallback isolation.
const AtmxMode = Java.loadClass('atm10expanded.activity.NativeLeaseExperiment')
const AtmxLive = Java.loadClass('atm10expanded.activity.LiveResidencyPolicy')
const AtmxTag = Java.loadClass('net.minecraft.nbt.CompoundTag')
const AtmxUuid = Java.loadClass('java.util.UUID')
const AtmxBlockPos = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxChunkPos = Java.loadClass('net.minecraft.world.level.ChunkPos')
const AtmxRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const atmxDataPos = new AtmxBlockPos(1024, 200, 0)
const atmxDisabledPos = new AtmxBlockPos(1026, 200, 0)
const atmxVanillaPos = new AtmxBlockPos(1028, 200, 0)
const atmxMarkerPos = new AtmxBlockPos(1025, 200, 0)
const atmxProfilePos = new AtmxBlockPos(1030, 200, 0)
const atmxRemote = new AtmxChunkPos(66, 2)
const atmxOwner = AtmxUuid.fromString('12340000-0000-4000-8000-000000000101')
const atmxNewOwner = AtmxUuid.fromString('12340000-0000-4000-8000-000000000102')
let atmxPhase = 'cold'
let atmxTicks = 0
let atmxData = null
let atmxDisabled = null
let atmxVanilla = null
let atmxProfile = 'data'

function atmxCheck(condition, why) {
    if (!condition) throw new Error(why)
}

function atmxBlockId(level, pos) {
    return String(AtmxRegistry.BLOCK.getKey(level.getBlockState(pos).getBlock()))
}

function atmxSeed(tile, mode, team) {
    tile.getSecurity().setOwnerUUID(atmxOwner)
    var record = new AtmxTag()
    record.putString('mode', mode)
    record.putUUID('owner', atmxOwner)
    if (team !== null) record.putUUID('team', team)
    tile.getPersistentData().put('atmx_chunk_activity', record)
    tile.getEnergyContainer().setEnergy(40000)
    tile.setChanged()
}

function atmxPoweredOffline() {
    var report = String(AtmxMode.status(atmxData))
    var titles = {data: 'Data residency', machinery: 'Compatible machinery and data', entities: 'Compatible entities and data'}
    var title = titles[atmxProfile]
    var count = atmxProfile === 'data' ? 'OFFLINE=2' : 'OFFLINE=1'
    atmxCheck(report.includes(title) && report.includes('2 selected') && report.includes('0 FE last tick') && report.includes(count),
              'Expected the persisted profile with conservative offline admission, got ' + report)
    atmxCheck(atmxData.getEnergyContainer().getEnergy() === 40000 && !atmxData.getActive(),
              'Offline controller unexpectedly paid or became active')
    return report
}

ServerEvents.tick(event => {
    if (atmxPhase === 'failed' || atmxPhase === 'done') return
    try {
        var level = event.server.overworld()
        var cache = level.getChunkSource()
        if (atmxPhase === 'cold') {
            atmxCheck(cache.getChunkNow(64, 0) === null && cache.getChunkNow(atmxRemote.x, atmxRemote.z) === null,
                      'A distant controller or selection was loaded before bootstrap')
            atmxCheck(level.getForcedChunks().isEmpty(), 'An old vanilla forced ticket survived')
            console.info('ATMX_MODE_COLD: no distant controller, selection, or persistent forced ticket')
            atmxPhase = 'wait'
        }
        if (atmxPhase === 'wait') {
            if (cache.getChunkNow(64, 0) === null) return
            var marker = atmxBlockId(level, atmxMarkerPos)
            if (marker !== 'minecraft:gold_block' && marker !== 'minecraft:emerald_block') return
            atmxData = level.getBlockEntity(atmxDataPos)
            atmxDisabled = level.getBlockEntity(atmxDisabledPos)
            atmxVanilla = level.getBlockEntity(atmxVanillaPos)
            atmxCheck(atmxData !== null && atmxDisabled !== null && atmxVanilla !== null,
                      'Expected three existing stabilizers')
            var selector = atmxBlockId(level, atmxProfilePos)
            var profiles = {'minecraft:iron_block': 'machinery', 'minecraft:lapis_block': 'entities'}
            atmxProfile = profiles[selector] || 'data'
            if (marker === 'minecraft:gold_block') {
                atmxSeed(atmxData, atmxProfile, atmxOwner)
                atmxSeed(atmxDisabled, 'disabled', null)
                atmxData.toggleChunkLoadingAt(4, 4)
                atmxVanilla.getEnergyContainer().setEnergy(40000)
                atmxDisabled.setActive(true)
                atmxCheck(!atmxDisabled.getChunkLoader().canOperate(), 'A controlled tile could request a legacy ticket')
                atmxPhase = 'seeded'
            } else {
                atmxCheck(atmxData.getSecurity().getOwnerUUID().equals(atmxOwner)
                          && atmxDisabled.getSecurity().getOwnerUUID().equals(atmxOwner),
                          'The existing Mekanism owner did not survive restart')
                atmxCheck(atmxData.getChunkSet().contains(atmxRemote), 'The existing selected cell was lost across restart')
                atmxPhase = 'reloaded'
            }
            atmxTicks = 0
        }
        atmxTicks++
        if (atmxPhase === 'seeded' || atmxPhase === 'reloaded') {
            if (atmxTicks < 4) return
            var report = atmxPoweredOffline()
            atmxCheck(String(AtmxMode.status(atmxDisabled)) === 'Artificial chunk activity is disabled.'
                      && atmxDisabled.getEnergyContainer().getEnergy() === 40000 && !atmxDisabled.getActive(),
                      'Disabled mode changed the native buffer or active state')
            if (atmxPhase === 'seeded') {
                atmxCheck(atmxVanilla.getEnergyContainer().getEnergy() < 40000 && atmxVanilla.getActive(),
                          'The untouched stabilizer no longer performs native billing')
                console.info('ATMX_MODE_SAVED ' + report)
                atmxPhase = 'await-unload'
            } else {
                console.info('ATMX_MODE_RELOADED ' + report)
                atmxPhase = 'await-replacement'
            }
            atmxTicks = 0
        } else if (atmxPhase === 'await-unload') {
            if (cache.getChunkNow(64, 0) === null && cache.getChunkNow(atmxRemote.x, atmxRemote.z) === null) {
                console.info('ATMX_MODE_UNLOADED: loaded anchor and selected cell released')
                atmxPhase = 'done'
            }
        } else if (atmxPhase === 'await-replacement') {
            if (atmxBlockId(level, atmxMarkerPos) !== 'minecraft:diamond_block') return
            var replacement = level.getBlockEntity(atmxDisabledPos)
            atmxCheck(replacement !== null && atmxDisabled.isRemoved()
                      && String(AtmxMode.status(replacement)) === 'Native stabilizer mode.',
                      'The replacement incorrectly inherited the destroyed block mode')
            atmxData.getSecurity().setOwnerUUID(atmxNewOwner)
            atmxCheck(AtmxLive.ownerTeam(atmxData).isPresent(), 'The replacement owner was absent from native FTB data')
            atmxCheck(String(AtmxMode.status(atmxData)).includes('current owner and FTB team authorize it'),
                      'An ownership transfer reused the old owner preference')
            replacement.getEnergyContainer().setEnergy(40000)
            atmxDisabled = replacement
            atmxTicks = 0
            atmxPhase = 'transferred'
        } else if (atmxPhase === 'transferred') {
            if (atmxTicks < 3) return
            atmxCheck(atmxData.getEnergyContainer().getEnergy() === 40000 && !atmxData.getActive()
                      && atmxDisabled.getEnergyContainer().getEnergy() < 40000 && atmxDisabled.getActive(),
                      'Transfer or physical replacement used the wrong billing route')
            console.info('ATMX_MODE_PASS: persisted ' + atmxProfile + ' and disabled modes, offline denial, replacement and ownership-transfer checks')
            atmxPhase = 'done'
        }
        if (atmxTicks > 160) throw new Error('Timed out in phase ' + atmxPhase)
    } catch (error) {
        atmxPhase = 'failed'
        console.error('ATMX_MODE_FAIL: ' + error)
    }
})
