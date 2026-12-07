// Native hopper and tank witness in a disposable saved world.
const HopperXpPos = Java.loadClass('net.minecraft.core.BlockPos')
const HopperXpOrb = Java.loadClass('net.minecraft.world.entity.ExperienceOrb')
const HopperXpDirection = Java.loadClass('net.minecraft.core.Direction')
const HopperXpRegistries = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const HopperXpId = Java.loadClass('net.minecraft.resources.ResourceLocation')
const HopperXpFluidStack = Java.loadClass('net.neoforged.neoforge.fluids.FluidStack')
const HopperXpAction = Java.loadClass('net.neoforged.neoforge.fluids.capability.IFluidHandler$FluidAction')
const HopperXpCaps = Java.loadClass('mob_grinding_utils.util.CapHelper')
const HopperXpExperience = Java.loadClass('com.enderio.enderio.foundation.util.ExperienceUtil')
const HopperXpFake = Java.loadClass('net.neoforged.neoforge.common.util.FakePlayerFactory')
const HopperXpProfile = Java.loadClass('com.mojang.authlib.GameProfile')
const HopperXpUuid = Java.loadClass('java.util.UUID')
const HopperXpVec = Java.loadClass('net.minecraft.world.phys.Vec3')
const HopperXpTag = Java.loadClass('net.minecraft.nbt.CompoundTag')
const hopperXpPartialId = HopperXpUuid.fromString('526f6f74-0000-4000-8000-00000000000b')
const hopperXpMarker = new HopperXpPos(65, 200, hopperXpZ)
const hopperXpCases = [
    {key: 'storage', x: 66, destination: true},
    {key: 'filteredReceiver', x: 82, destination: true},
    {key: 'exactCapacity', x: 98, destination: false},
    {key: 'fullReceiver', x: 114, destination: true},
    {key: 'obelisk', x: 130, destination: true},
    {key: 'merged', x: 146, destination: true, merged: true},
    {key: 'partialMerged', x: 162, destination: false, merged: true}
]
let hopperXpTicks = 0
let hopperXpStartingTick = -1
let hopperXpDone = false
let hopperXpOrbs = {}

function hopperXpTank(world, x) {
    var block = world.getBlockEntity(new HopperXpPos(x, 200, hopperXpZ))
    if (block === null) throw new Error('Missing hopper or tank at ' + x)
    return block.getFluidTank()
}

function hopperXpStart(world) {
    var fluid = HopperXpRegistries.FLUID.get(HopperXpId.parse('mob_grinding_utils:fluid_xp'))
    for (var entry of hopperXpCases) {
        var pos = new HopperXpPos(entry.x, 200, hopperXpZ)
        var hopper = world.getBlockEntity(pos)
        if (entry.destination) {
            hopper.toggleMode(HopperXpDirection.EAST)
            hopper.toggleMode(HopperXpDirection.EAST)
            if (String(hopper.getSideStatus(HopperXpDirection.EAST)) !== 'STATUS_OUTPUT_FLUID') {
                throw new Error('The native hopper did not select fluid output')
            }
        }
        if (entry.key === 'filteredReceiver') {
            var handler = HopperXpCaps.getFluidHandler(world, pos.east(), HopperXpDirection.WEST).orElseThrow()
            if (handler.fill(new HopperXpFluidStack(fluid, 20), HopperXpAction.SIMULATE) !== 0) {
                throw new Error('The filtered receiver accepted the test fluid')
            }
        }
        if (entry.key === 'exactCapacity' || entry.key === 'fullReceiver' || entry.key === 'partialMerged') {
            var tank = entry.destination ? hopperXpTank(world, entry.x + 1) : hopper.getTank(HopperXpDirection.UP)
            var amount = tank.getCapacity() - (entry.destination ? 0 : entry.merged ? 140 : 280)
            if (tank.fill(new HopperXpFluidStack(fluid, amount), HopperXpAction.EXECUTE) !== amount) {
                throw new Error('The seeded tank did not reach its intended starting amount')
            }
        }
        var orb = new HopperXpOrb(world, entry.x + 0.5, 201.05, hopperXpZ + 0.5, entry.merged ? 7 : 14)
        if (entry.merged) {
            var tag = new HopperXpTag()
            orb.addAdditionalSaveData(tag)
            var group = new HopperXpTag()
            if (entry.key === 'partialMerged') {
                group.putInt('3', 1)
                group.putInt('4', 1)
                group.putInt('7', 1)
                tag.putInt('Count', 3)
            } else {
                group.putInt('7', 2)
                tag.putInt('Count', 2)
            }
            tag.put('clumpedMap', group)
            orb.readAdditionalSaveData(tag)
            if (orb.getValue() !== 14) throw new Error('The Clumps fixture did not represent 14 XP')
        }
        if (entry.key === 'partialMerged') orb.setUUID(hopperXpPartialId)
        orb.setNoGravity(true)
        orb.setDeltaMovement(HopperXpVec.ZERO)
        if (!world.addFreshEntity(orb)) throw new Error('Could not spawn the fixture orb: ' + entry.key)
        hopperXpOrbs[entry.key] = orb
    }
}

function hopperXpRead(world, restored) {
    var result = {restored: restored}
    for (var entry of hopperXpCases) {
        var hopper = world.getBlockEntity(new HopperXpPos(entry.x, 200, hopperXpZ))
        var source = hopper.getTank(HopperXpDirection.UP)
        var row = {hopperMb: source.getFluidAmount(), hopperCapacity: source.getCapacity()}
        if (entry.destination) {
            var receiver = HopperXpCaps.getFluidHandler(world, new HopperXpPos(entry.x + 1, 200, hopperXpZ),
                                                       HopperXpDirection.WEST).orElseThrow()
            var stack = receiver.getFluidInTank(0)
            row.receiverMb = stack.getAmount()
            row.receiverCapacity = receiver.getTankCapacity(0)
            row.receiverFluid = String(HopperXpRegistries.FLUID.getKey(stack.getFluid()))
        }
        if (!restored) row.orbPresent = hopperXpOrbs[entry.key].isAlive()
        if (!restored && entry.key === 'partialMerged') {
            var partial = hopperXpOrbs[entry.key]
            if (partial === null || !partial.isAlive()) {
                throw new Error('Missing partial orb on restored=' + restored + ' at ' + row.hopperMb + ' mB')
            }
            var data = new HopperXpTag()
            partial.addAdditionalSaveData(data)
            row.remainingOrbCount = data.getInt('Count')
            var group = data.getCompound('clumpedMap')
            row.remainingOrbMap = {}
            var sizes = group.getAllKeys().iterator()
            while (sizes.hasNext()) {
                var denomination = String(sizes.next())
                row.remainingOrbMap[denomination] = group.getInt(denomination)
            }
        }
        result[entry.key] = row
    }
    return result
}

ServerEvents.tick(event => {
    if (hopperXpDone) return
    var world = event.server.overworld()
    if (!world.isLoaded(hopperXpMarker)) return
    var marker = String(HopperXpRegistries.BLOCK.getKey(world.getBlockState(hopperXpMarker).getBlock()))
    if (marker !== 'minecraft:diamond_block' && marker !== 'minecraft:gold_block') return
    try {
        var restored = marker === 'minecraft:gold_block'
        var now = ++hopperXpTicks
        if (!restored && hopperXpStartingTick < 0) {
            hopperXpStart(world)
            hopperXpStartingTick = now
            return
        }
        if ((restored && now < 40) || (!restored && now - hopperXpStartingTick < 40)) return
        hopperXpDone = true
        var observed = hopperXpRead(world, restored)
        if (restored) {
            var obelisk = world.getBlockEntity(new HopperXpPos(131, 200, hopperXpZ))
            var profile = new HopperXpProfile(HopperXpUuid.fromString('526f6f74-0000-4000-8000-00000000000a'), 'ATMXHopperProbe')
            var player = HopperXpFake.get(world, profile)
            var xp = HopperXpExperience.getPlayerTotalXp(player)
            obelisk.addAllXpToPlayer(player)
            observed.withdrawal = {points: HopperXpExperience.getPlayerTotalXp(player) - xp,
                                   remainingMb: obelisk.getFluidTank().getFluidAmount()}
        }
        console.info('ATMX_HOPPER_XP ' + JSON.stringify(observed))
    } catch (error) {
        hopperXpDone = true
        console.error('ATMX_HOPPER_XP_FAIL ' + error)
    }
})
