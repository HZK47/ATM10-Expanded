// Read exact native model selections after resource reload in a disposable world.
const MimicRegistry = Java.loadClass('dev.shadowsoffire.hostilenetworks.data.DataModelRegistry')
const MimicBuiltIns = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const MimicId = Java.loadClass('net.minecraft.resources.ResourceLocation')
let mimicObserved = false

ServerEvents.tick(event => {
    if (mimicObserved) return
    mimicObserved = true
    try {
        var model = MimicRegistry.INSTANCE.getValue(MimicId.parse('hostilenetworks:artifacts/mimic'))
        if (model === null) throw new Error('Expected the existing registered mimic model')
        var loot = []
        var it = model.fabDrops().iterator()
        while (it.hasNext()) {
            var stack = it.next()
            loot.push([String(MimicBuiltIns.ITEM.getKey(stack.getItem())), stack.getCount()])
        }
        var base = model.baseDrop()
        console.info('ATMX_HNN_MIMIC ' + JSON.stringify({
            entity: String(MimicBuiltIns.ENTITY_TYPE.getKey(model.entity())),
            inputMatrix: model.input().test(Item.of('hostilenetworks:prediction_matrix')),
            cost: model.simCost(),
            base: [String(MimicBuiltIns.ITEM.getKey(base.getItem())), base.getCount()],
            loot: loot
        }))
    } catch (error) {
        console.error('ATMX_HNN_MIMIC_FAIL ' + error)
    }
})