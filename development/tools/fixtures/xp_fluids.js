// Disposable-server fixture for the unchanged native CEI conversion helpers.
const AtmxXpRegistries = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const AtmxXpId = Java.loadClass('net.minecraft.resources.ResourceLocation')
const AtmxXpPos = Java.loadClass('net.minecraft.core.BlockPos')
const AtmxXpStack = Java.loadClass('net.neoforged.neoforge.fluids.FluidStack')
const AtmxXpHelper = Java.loadClass('plus.dragons.createenchantmentindustry.common.fluids.experience.ExperienceHelper')
const AtmxXpReliquary = Java.loadClass('reliquary.util.XpHelper')

const atmxXpFluids = [
    'enderio:fluid_xp_juice_still',
    'industrialforegoing:essence',
    'justdirethings:xp_fluid_source',
    'mob_grinding_utils:fluid_xp',
    'pneumaticcraft:memory_essence',
    'reliquary:xp_still',
    'sophisticatedcore:xp_still'
]
let atmxXpRan = false

function atmxXpAssert(condition, detail) {
    if (!condition) throw new Error(detail)
}

function atmxXpCheckFluid(id) {
    var location = AtmxXpId.parse(id)
    atmxXpAssert(AtmxXpRegistries.FLUID.containsKey(location), 'Missing fluid ' + id)
    var fluid = AtmxXpRegistries.FLUID.get(location)
    var probe = new AtmxXpStack(fluid, 1)
    var unit = AtmxXpHelper.getExperienceFluidUnit(probe.getFluidHolder())
    atmxXpAssert(unit === 20, 'Unexpected conversion unit for ' + id + ': ' + unit)
    for (var points of [1, 1395, 1000000]) {
        var amount = AtmxXpHelper.getFluidFromExperience(probe, points)
        atmxXpAssert(amount === points * unit, 'Incorrect fluid from ' + points + ' XP for ' + id)
        atmxXpAssert(AtmxXpHelper.getExperienceFromFluid(new AtmxXpStack(fluid, amount)) === points, 'Round trip mismatch for ' + id)
        atmxXpAssert(AtmxXpHelper.getExperienceFromFluid(new AtmxXpStack(fluid, amount - 1)) === points - 1, 'Unexpected rounding gain for ' + id)
    }
    console.info('ATMX_XP_FLUID ' + id + ' 20 1000000')
}

ServerEvents.tick(event => {
    if (atmxXpRan) return
    try {
        var world = event.server.overworld()
        var pos = new AtmxXpPos(1, 200, 1)
        if (!world.isLoaded(pos)) return
        var block = String(AtmxXpRegistries.BLOCK.getKey(world.getBlockState(pos).getBlock()))
        if (block !== 'minecraft:gold_block') return
        atmxXpRan = true
        for (var fluid of atmxXpFluids) atmxXpCheckFluid(fluid)
        atmxXpAssert(AtmxXpReliquary.experienceToLiquid(1395) === 27900, 'Reliquary round trip basis changed')
        atmxXpAssert(AtmxXpReliquary.liquidToExperience(27900) === 1395, 'Reliquary experience mismatch')
        for (var sample of [[30, 1395], [50, 5345], [100, 30970], [200, 149720], [500, 1045970], [1000, 4339720]]) {
            atmxXpAssert(AtmxXpHelper.getExperienceForTotalLevel(sample[0]) === sample[1], 'Level math mismatch: ' + sample[0])
        }
        console.info('ATMX_XP_PASS: seven fluid mappings, conversions, remainders and cumulative XP checked')
    } catch (error) {
        atmxXpRan = true
        console.error('ATMX_XP_FAIL: ' + error)
    }
})
