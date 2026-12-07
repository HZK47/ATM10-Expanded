// Measure the native powered Crusher, accepted output, and its full-tank behavior.
const CrusherPos = Java.loadClass('net.minecraft.core.BlockPos')
const CrusherSpider = Java.loadClass('net.minecraft.world.entity.monster.Spider')
const CrusherEntity = Java.loadClass('net.minecraft.world.entity.EntityType')
const CrusherRegistries = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const CrusherId = Java.loadClass('net.minecraft.resources.ResourceLocation')
const CrusherStack = Java.loadClass('net.neoforged.neoforge.fluids.FluidStack')
const CrusherAction = Java.loadClass('net.neoforged.neoforge.fluids.capability.IFluidHandler$FluidAction')
const CrusherFluids = Java.loadClass('net.neoforged.neoforge.fluids.FluidUtil')
const CrusherXP = Java.loadClass('com.enderio.enderio.foundation.util.ExperienceUtil')
const CrusherFake = Java.loadClass('net.neoforged.neoforge.common.util.FakePlayerFactory')
const CrusherProfile = Java.loadClass('com.mojang.authlib.GameProfile')
const CrusherUuid = Java.loadClass('java.util.UUID')
const crusherMarker = new CrusherPos(65, 200, 50)
const crusherCases = [
    {key: 'powered', x: 66, initialFe: 1000},
    {key: 'full', x: 82, initialFe: 1000},
    {key: 'unpowered', x: 98, initialFe: 0}
]
let crusherTicks = 0
let crusherComplete = false
let crusherMobs = {}

function crusherTank(machine) {
    var tanks = machine.getMultiTankComponent().getTanks()
    if (tanks.size() !== 1) throw new Error('Expected one native Crusher tank')
    return tanks.iterator().next()
}

function crusherStart(level) {
    var essence = CrusherRegistries.FLUID.get(CrusherId.parse('industrialforegoing:essence'))
    for (var entry of crusherCases) {
        var machine = level.getBlockEntity(new CrusherPos(entry.x, 200, 50))
        if (machine === null) throw new Error('Missing Mob Crusher at ' + entry.x)
        var energy = machine.getEnergyStorage()
        energy.setEnergyStored(entry.initialFe)
        if (energy.getEnergyStored() !== entry.initialFe) throw new Error('Starting FE differs')
        var tank = crusherTank(machine)
        if (entry.key === 'full') {
            var capacity = tank.getCapacity()
            if (tank.fillForced(new CrusherStack(essence, capacity), CrusherAction.EXECUTE) !== capacity) {
                throw new Error('The full-tank fixture did not reach capacity')
            }
        }
        var mob = new CrusherSpider(CrusherEntity.SPIDER, level)
        mob.setNoAi(true)
        mob.setNoGravity(true)
        mob.setPersistenceRequired()
        mob.setPos(machine.getWorkingArea().bounds().getCenter())
        if (!level.addFreshEntity(mob)) throw new Error('Could not place the real fixture mob')
        crusherMobs[entry.key] = mob
    }
}

function crusherRead(level, restored) {
    var rows = {restored: restored}
    var obelisk = level.getBlockEntity(new CrusherPos(67, 200, 50))
    if (obelisk === null) throw new Error('Missing Ender IO XP Obelisk')
    for (var entry of crusherCases) {
        var machine = level.getBlockEntity(new CrusherPos(entry.x, 200, 50))
        var tank = crusherTank(machine)
        rows[entry.key] = {
            tankMb: tank.getFluidAmount(), tankCapacity: tank.getCapacity(), fe: machine.getEnergyStorage().getEnergyStored(),
            fluid: String(CrusherRegistries.FLUID.getKey(tank.getFluid().getFluid()))
        }
        if (!restored) rows[entry.key].mobAlive = crusherMobs[entry.key].isAlive()
        if (entry.key === 'powered' && !restored) {
            var offered = tank.getFluid().copyWithAmount(100)
            rows.transferredMb = CrusherFluids.tryFluidTransfer(obelisk.getFluidHandler(), tank, offered, true).getAmount()
            rows[entry.key].remainingMb = tank.getFluidAmount()
        }
    }
    rows.obeliskMb = obelisk.getFluidTank().getFluidAmount()
    if (restored) {
        var id = CrusherUuid.fromString('526f6f74-0000-4000-8000-00000000000c')
        var actor = CrusherFake.get(level, new CrusherProfile(id, 'ATMXCrusherProbe'))
        var startingXp = CrusherXP.getPlayerTotalXp(actor)
        obelisk.addAllXpToPlayer(actor)
        rows.withdrawnPoints = CrusherXP.getPlayerTotalXp(actor) - startingXp
        rows.obeliskRemainingMb = obelisk.getFluidTank().getFluidAmount()
    }
    return rows
}

ServerEvents.tick(event => {
    if (crusherComplete) return
    var world = event.server.overworld()
    if (!world.isLoaded(crusherMarker)) return
    var block = String(CrusherRegistries.BLOCK.getKey(world.getBlockState(crusherMarker).getBlock()))
    if (block !== 'minecraft:diamond_block' && block !== 'minecraft:gold_block') return
    try {
        var restored = block === 'minecraft:gold_block'
        var tick = ++crusherTicks
        if (!restored && tick === 1) crusherStart(world)
        if (tick < (restored ? 40 : 160)) return
        crusherComplete = true
        console.info('ATMX_XP_CRUSHER ' + JSON.stringify(crusherRead(world, restored)))
    } catch (error) {
        crusherComplete = true
        console.error('ATMX_XP_CRUSHER_FAIL ' + error)
    }
})
