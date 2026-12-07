// Two real routers and two ordinary Ender IO fluid tanks in a disposable world.
const RouterXpPos = Java.loadClass('net.minecraft.core.BlockPos')
const RouterXpOrb = Java.loadClass('net.minecraft.world.entity.ExperienceOrb')
const RouterXpType = Java.loadClass('me.desht.modularrouters.integration.XPCollection$XPCollectionType')
const RouterXpHelper = Java.loadClass('net.p3pp3rf1y.sophisticatedcore.util.XpHelper')
const RouterXpRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const xpRouterMarker = new RouterXpPos(65, 200, 2)
let xpRouterStarted = -1
let xpRouterTicks = 0
let xpRouterDone = false

function configureXpRouter(level, x, mode) {
    var router = level.getBlockEntity(new RouterXpPos(x, 200, 2))
    if (router === null || !mode.isAvailable()) throw new Error('Router or registered XP mode is missing: ' + mode)
    var vacuum = Item.of('modularrouters:vacuum_module['
        + 'modularrouters:augments=[{slot:0,item:{id:"modularrouters:xp_vacuum_augment",count:1}}],'
        + 'modularrouters:vacuum_settings={auto_eject:true,type:"' + mode.getSerializedName() + '"}]')
    router.getModules().setStackInSlot(0, vacuum)
    level.addFreshEntity(new RouterXpOrb(level, x + 0.5, 201.25, 2.5, 14))
}

function observeXpTank(level, x) {
    var tile = level.getBlockEntity(new RouterXpPos(x, 200, 2))
    if (tile === null) throw new Error('The adjacent Ender IO fluid tank is missing')
    var fluid = tile.getFluidTank().getFluid()
    return {mb: fluid.getAmount(), fluid: String(RouterXpRegistry.FLUID.getKey(fluid.getFluid()))}
}

ServerEvents.tick(event => {
    if (xpRouterDone) return
    var world = event.server.overworld()
    if (!world.isLoaded(xpRouterMarker)) return
    var marker = String(RouterXpRegistry.BLOCK.getKey(world.getBlockState(xpRouterMarker).getBlock()))
    if (marker !== 'minecraft:diamond_block' && marker !== 'minecraft:gold_block') return
    try {
        var restoring = marker === 'minecraft:gold_block'
        var now = ++xpRouterTicks
        if (!restoring && xpRouterStarted < 0) {
            configureXpRouter(world, 66, RouterXpType.IF_ESSENCE)
            configureXpRouter(world, 98, RouterXpType.SOPHISTICATED_EXPERIENCE)
            xpRouterStarted = now
            return
        }
        var a = observeXpTank(world, 67)
        var b = observeXpTank(world, 99)
        if (!restoring && (a.mb === 0 || b.mb === 0) && now - xpRouterStarted < 180) return
        xpRouterDone = true
        console.info('ATMX_ROUTER_XP ' + JSON.stringify({
            restored: restoring, essence: a, sophisticated: b,
            sophisticatedNativeXp: RouterXpHelper.liquidToExperience(b.mb),
            essenceMbPerPoint: RouterXpType.IF_ESSENCE.getXpRatio(),
            sophisticatedMbPerPoint: RouterXpType.SOPHISTICATED_EXPERIENCE.getXpRatio()
        }))
    } catch (error) {
        xpRouterDone = true
        console.error('ATMX_ROUTER_XP_FAIL ' + error)
    }
})
