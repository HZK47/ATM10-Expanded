// Use the common coordinator with explicit synthetic permission inputs, then verify real offline denial.
const MixedScope = Java.loadClass('atm10expanded.activity.ScopedMachineTicks')
const MixedNative = Java.loadClass('atm10expanded.activity.NativeLeaseExperiment')
const MixedPowered = Java.loadClass('atm10expanded.activity.PoweredResidency')
const MixedPermission = Java.loadClass('atm10expanded.activity.PoweredResidency$Permission')
const MixedLimits = Java.loadClass('atm10expanded.activity.AdmissionPlanner$Limits')
const MixedLease = Java.loadClass('atm10expanded.activity.NativeRegionLease')
const MixedChunk = Java.loadClass('net.minecraft.world.level.ChunkPos')
const MixedPos = Java.loadClass('net.minecraft.core.BlockPos')
const MixedArray = Java.loadClass('java.util.ArrayList')
const MixedSet = Java.loadClass('java.util.HashSet')
const MixedStack = Java.loadClass('net.minecraft.world.item.ItemStack')
const MixedItems = Java.loadClass('net.minecraft.world.item.Items')
const MixedRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const MixedUuid = Java.loadClass('java.util.UUID')
const MixedPolicy = Java.loadClass('atm10expanded.activity.LiveResidencyPolicy')
const MixedNbt = Java.loadClass('net.minecraft.nbt.CompoundTag')
const mixedOwner = MixedUuid.fromString('12340000-0000-4000-8000-000000000103')
const mixedChunk = new MixedChunk(96, 0)
const mixedHopperPos = new MixedPos(1540, 200, 4)
const mixedFurnacePos = new MixedPos(1546, 200, 4)
const mixedDataPos = new MixedPos(1539, 200, 6)
const mixedMachinePos = new MixedPos(1544, 200, 4)
const mixedMarkerPos = new MixedPos(1547, 200, 4)
let mixedPhase = 'setup'
let mixedCount = 0
let mixedMachine = null
let mixedData = null
let mixedFurnace = null
let mixedHopper = null
let mixedTeam = null
let mixedCoordinator = null
let mixedLease = null
let mixedCells = null
let mixedSet = null
let mixedBefore = 0

function mixedAssert(condition, detail) {
    if (!condition) throw new Error(detail)
}
function mixedPlan(energy, connected) {
    mixedData.getEnergyContainer().setEnergy(250)
    mixedMachine.getEnergyContainer().setEnergy(energy)
    var permissions = new MixedArray()
    permissions.add(new MixedPermission(mixedData, true, connected, mixedSet, false))
    permissions.add(new MixedPermission(mixedMachine, true, connected, mixedSet, true))
    var result = mixedCoordinator.tick(permissions, new MixedSet())
    var charges = result.chargedJoules().values().iterator()
    var dataDebit = 0
    while (charges.hasNext()) dataDebit += Number(charges.next())
    var plannedQuote = 0
    var decisions = result.plan().decisions().iterator()
    while (decisions.hasNext()) plannedQuote += decisions.next().quotedFePerTick()
    mixedAssert(dataDebit === (connected ? 250 : 0),
                'Expected one real data debit, got ' + dataDebit)
    return plannedQuote
}
function mixedRead(level) {
    var receipt = MixedScope.lastReceipt(level)
    mixedAssert(receipt !== null && receipt.tick() === level.getServer().getTickCount() &&
               String(receipt.result()) === 'ADMITTED' && receipt.chargedJoules() === 12250 && receipt.machines() === 2,
               'Expected two real machines and the marginal 4,900 FE debit, got ' + receipt)
    mixedAssert(mixedMachine.getEnergyContainer().getEnergy() === 0 &&
               mixedData.getEnergyContainer().getEnergy() === 0, 'A payer balance did not reflect its exact debit')
}

ServerEvents.tick(event => {
    if (mixedPhase === 'failed' || mixedPhase === 'done') return
    try {
        var level = event.server.overworld()
        var cache = level.getChunkSource()
        if (mixedPhase === 'setup') {
            if (cache.getChunkNow(96, 0) === null ||
                String(MixedRegistry.BLOCK.getKey(level.getBlockState(mixedMarkerPos).getBlock())) !== 'minecraft:gold_block') return
            mixedMachine = level.getBlockEntity(mixedMachinePos)
            mixedData = level.getBlockEntity(mixedDataPos)
            mixedFurnace = level.getBlockEntity(mixedFurnacePos)
            mixedHopper = level.getBlockEntity(mixedHopperPos)
            mixedAssert(mixedMachine !== null && mixedData !== null && mixedFurnace !== null && mixedHopper !== null,
                        'Expected separate data and machinery payers, hopper and furnace')
            mixedMachine.getSecurity().setOwnerUUID(mixedOwner)
            mixedData.getSecurity().setOwnerUUID(mixedOwner)
            mixedTeam = MixedPolicy.ownerTeam(mixedMachine).orElseThrow().getTeamId()
            mixedCoordinator = new MixedPowered(event.server, new MixedLimits(25, 9, 4, 0, 3, 10))
            mixedCoordinator.register(mixedData, String(mixedTeam))
            mixedCoordinator.register(mixedMachine, String(mixedTeam))
            mixedLease = new MixedLease(level, 0)
            mixedCells = new MixedArray()
            mixedCells.add(mixedChunk)
            mixedSet = new MixedSet()
            mixedSet.add(mixedChunk)
            mixedPhase = 'idle'
            console.info('ATMX_MIXED_READY prepared two payers and two native machines')
        }
        if (mixedLease !== null) mixedLease.renew(mixedCells)
        if (mixedPhase === 'idle') {
            if (!level.getForcedChunks().isEmpty() || ++mixedCount < 350) return
            mixedHopper.setItem(0, new MixedStack(MixedItems.COBBLESTONE, 64))
            mixedFurnace.setItem(0, new MixedStack(MixedItems.RAW_IRON, 1))
            mixedFurnace.setItem(1, new MixedStack(MixedItems.COAL, 1))
            mixedAssert(mixedPlan(12249, true) === 100, 'Insufficient machinery funds must leave only the data purchase')
            mixedPhase = 'data-only'
        } else if (mixedPhase === 'data-only') {
            mixedAssert(MixedScope.lastReceipt(level) === null && mixedHopper.getItem(0).getCount() === 64 &&
                        mixedMachine.getEnergyContainer().getEnergy() === 12249, 'Data residency caused unintended machine work')
            console.info('ATMX_MIXED_DATA_ONLY ' + JSON.stringify({dataFe: 100, machineryFe: 0, hopperMoved: 0}))
            mixedAssert(mixedPlan(12250, true) === 5000, 'Data and machinery quotes should total 5,000 FE')
            mixedLease.close()
            mixedLease = null
            mixedCount = 0
            mixedPhase = 'paid'
        } else if (mixedPhase === 'paid') {
            mixedRead(level)
            mixedAssert(!level.shouldTickBlocksAt(mixedHopperPos) && cache.getChunkNow(96, 0) !== null,
                        'The data lease did not keep its exact native eligibility')
            if (++mixedCount < 208) {
                mixedAssert(mixedPlan(12250, true) === 5000, 'Overlap stopped allocating the exact marginal fees')
                return
            }
            var moved = 64 - mixedHopper.getItem(0).getCount()
            var output = mixedFurnace.getItem(2)
            mixedAssert(moved === 26 && output.getCount() === 1 &&
                        String(MixedRegistry.ITEM.getKey(output.getItem())) === 'minecraft:iron_ingot',
                        'Expected one native iron smelt and 26 hopper transfers, found ' + moved + ' and ' + output)
            console.info('ATMX_MIXED_PAID ' + JSON.stringify({
                ticks: 208, dataFePerTick: 100, machineryFePerTick: 4900, totalFePerTick: 5000, hopperMoved: moved, ingots: 1
            }))
            mixedLease = new MixedLease(level, 0)
            mixedLease.renew(mixedCells)
            mixedBefore = mixedHopper.getItem(0).getCount()
            mixedAssert(mixedPlan(12250, false) === 0, 'Offline permissions admitted powered work')
            mixedCoordinator.close()
            mixedCoordinator = null
            var mode = new MixedNbt()
            mode.putString('mode', 'machinery')
            mode.putUUID('owner', mixedOwner)
            mode.putUUID('team', mixedTeam)
            mixedMachine.getPersistentData().put('atmx_chunk_activity', mode)
            mixedMachine.setChanged()
            MixedNative.observe(mixedMachine)
            mixedCount = 0
            mixedPhase = 'owned-offline'
        } else if (mixedPhase === 'owned-offline') {
            mixedAssert(mixedHopper.getItem(0).getCount() === mixedBefore &&
                        mixedMachine.getEnergyContainer().getEnergy() === 12250, 'The real offline owner was charged or ran a machine')
            if (++mixedCount < 16) return
            var status = String(MixedNative.status(mixedMachine))
            mixedAssert(status.includes('Compatible machinery') && status.includes('OFFLINE'),
                        'The real owner-scoped policy did not report offline machinery: ' + status)
            console.info('ATMX_MIXED_OWNED_OFFLINE ' + JSON.stringify({ticks: 16, joules: 0, hopperMoved: 0, status: status}))
            mixedLease.close()
            mixedLease = null
            mixedCount = 0
            mixedPhase = 'release'
        } else if (mixedPhase === 'release') {
            if (cache.getChunkNow(96, 0) === null) {
                console.info('ATMX_MIXED_PASS shared data and machine fees, native smelting and real offline policy')
                mixedPhase = 'done'
            } else if (++mixedCount > 100) throw new Error('The paid data footprint remained loaded')
        }
    } catch (error) {
        mixedPhase = 'failed'
        console.error('ATMX_MIXED_FAIL ' + error)
        if (mixedLease !== null) mixedLease.close()
        if (mixedCoordinator !== null) mixedCoordinator.close()
    }
})
