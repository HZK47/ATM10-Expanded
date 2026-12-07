// Observe native XP and fluid changes on a disposable world with no network player.
const ObeliskRegistries = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const ObeliskId = Java.loadClass('net.minecraft.resources.ResourceLocation')
const ObeliskPos = Java.loadClass('net.minecraft.core.BlockPos')
const ObeliskStack = Java.loadClass('net.neoforged.neoforge.fluids.FluidStack')
const ObeliskFluids = Java.loadClass('net.neoforged.neoforge.fluids.FluidUtil')
const ObeliskAction = Java.loadClass('net.neoforged.neoforge.fluids.capability.IFluidHandler$FluidAction')
const ObeliskXp = Java.loadClass('com.enderio.enderio.foundation.util.ExperienceUtil')
const ObeliskFake = Java.loadClass('net.neoforged.neoforge.common.util.FakePlayerFactory')
const ObeliskProfile = Java.loadClass('com.mojang.authlib.GameProfile')
const ObeliskUuid = Java.loadClass('java.util.UUID')
const obeliskMarker = new ObeliskPos(3, 200, 1)
let obeliskRan = false

function obeliskAssert(condition, why) {
    if (!condition) throw new Error(why)
}
function obeliskPlayer(level, points, suffix) {
    var id = ObeliskUuid.fromString('526f6f74-0000-4000-8000-00000000000' + suffix)
    var player = ObeliskFake.get(level, new ObeliskProfile(id, 'ATMXObelisk' + suffix))
    player.giveExperiencePoints(points)
    obeliskAssert(ObeliskXp.getPlayerTotalXp(player) === points, 'Unexpected synthetic starting XP')
    return player
}
function obeliskMeasure(tank, actor, operation) {
    var fluidBefore = tank.getFluidAmount()
    var xpBefore = ObeliskXp.getPlayerTotalXp(actor)
    operation()
    var fluidChange = tank.getFluidAmount() - fluidBefore
    var xpChange = ObeliskXp.getPlayerTotalXp(actor) - xpBefore
    return {fluidChangeMb: fluidChange, playerChangeXp: xpChange, valueDeltaMb: fluidChange + 20 * xpChange}
}

ServerEvents.tick(event => {
    if (obeliskRan) return
    try {
        var level = event.server.overworld()
        if (!level.isLoaded(obeliskMarker)) return
        var marker = String(ObeliskRegistries.BLOCK.getKey(level.getBlockState(obeliskMarker).getBlock()))
        if (marker !== 'minecraft:gold_block' && marker !== 'minecraft:diamond_block') return
        obeliskRan = true
        var source = level.getBlockEntity(new ObeliskPos(1, 200, 1))
        var destination = level.getBlockEntity(new ObeliskPos(2, 200, 1))
        obeliskAssert(source !== null && destination !== null, 'Expected two native XP obelisks')
        var tank = source.getFluidTank()
        var other = destination.getFluidTank()
        if (marker === 'minecraft:diamond_block') {
            console.info('ATMX_OBELISK_RESTART ' + JSON.stringify({
                sourceMb: tank.getFluidAmount(), destinationMb: other.getFluidAmount()
            }))
            return
        }
        var fluid = ObeliskRegistries.FLUID.get(ObeliskId.parse('enderio:fluid_xp_juice_still'))
        var normal = obeliskPlayer(level, 21, '1')
        var stored = obeliskMeasure(tank, normal, () => source.removeAllXpFromPlayer(normal))
        var recovered = obeliskMeasure(tank, normal, () => source.addAllXpToPlayer(normal))
        obeliskAssert(stored.fluidChangeMb === 420 && recovered.fluidChangeMb === -420 &&
                      stored.valueDeltaMb === 0 && recovered.valueDeltaMb === 0, 'Normal round trip did not conserve 21 XP')
        var capacity = tank.getCapacity()
        obeliskAssert(tank.fill(new ObeliskStack(fluid, capacity - 11), ObeliskAction.EXECUTE) === capacity - 11,
                      'Could not set up the existing capacity boundary')
        obeliskAssert(other.fill(new ObeliskStack(fluid, 19), ObeliskAction.EXECUTE) === 19,
                      'Could not set up a sub-point withdrawal boundary')
        var depositor = obeliskPlayer(level, 1, '2')
        var collector = obeliskPlayer(level, 0, '3')
        var deposit = obeliskMeasure(tank, depositor, () => source.removeAllXpFromPlayer(depositor))
        var withdrawal = obeliskMeasure(other, collector, () => destination.addLevelsToPlayer(collector, 1))
        tank.setFluid(new ObeliskStack(fluid, capacity - 31))
        other.setFluid(new ObeliskStack(fluid, 39))
        var partialDepositor = obeliskPlayer(level, 2, '4')
        var partialCollector = obeliskPlayer(level, 0, '5')
        var depositWhole = obeliskMeasure(tank, partialDepositor, () => source.removeAllXpFromPlayer(partialDepositor))
        var withdrawalWhole = obeliskMeasure(other, partialCollector, () => destination.addLevelsToPlayer(partialCollector, 1))
        obeliskAssert(depositWhole.playerChangeXp === -1 && withdrawalWhole.playerChangeXp === 1,
                      'A partial transaction should still move one complete point')

        tank.setFluid(new ObeliskStack(fluid, capacity - 4))
        other.setFluid(new ObeliskStack(fluid, 19))
        var into = source.getFluidHandler()
        var outOf = destination.getFluidHandler()
        var offered = new ObeliskStack(fluid, 7)
        var simulated = ObeliskFluids.tryFluidTransfer(into, outOf, offered, false).getAmount()
        obeliskAssert(tank.getFluidAmount() === capacity - 4 && other.getFluidAmount() === 19,
                      'Raw simulation modified either tank')
        var moved = ObeliskFluids.tryFluidTransfer(into, outOf, offered, true).getAmount()
        var full = ObeliskFluids.tryFluidTransfer(into, outOf, offered, true).getAmount()
        obeliskAssert(simulated === 4 && moved === 4 && full === 0 &&
                      tank.getFluidAmount() === capacity && other.getFluidAmount() === 15,
                      'Raw fluid transfer did not conserve the sub-point remainder at a full tank')
        console.info('ATMX_OBELISK_OBSERVED ' + JSON.stringify({
            capacityMb: capacity, stored: stored, recovered: recovered, deposit: deposit, withdrawal: withdrawal,
            depositWhole: depositWhole, withdrawalWhole: withdrawalWhole,
            raw: {simulatedMb: simulated, movedMb: moved, movedIntoFullMb: full,
                  sourceMb: tank.getFluidAmount(), destinationMb: other.getFluidAmount()}
        }))
    } catch (error) {
        obeliskRan = true
        console.error('ATMX_OBELISK_ERROR ' + error)
    }
})
