// Read the actual native advancement tree without awarding any advancement.
const DungeonsId = Java.loadClass('net.minecraft.resources.ResourceLocation')
const DungeonsAdvancements = [
    'dungeons_arise:wda_root',
    'dungeons_arise:find_fishing_hut',
    'dungeons_arise:find_thornborn_towers'
]
let dungeonsRead = false

ServerEvents.tick(event => {
    if (dungeonsRead) return
    dungeonsRead = true
    try {
        var manager = event.server.getAdvancements()
        var state = {}
        for (var name of DungeonsAdvancements) {
            var id = DungeonsId.parse(name)
            var holder = manager.get(id)
            var node = manager.tree()['get(net.minecraft.resources.ResourceLocation)'](id)
            state[name] = {
                inTree: node !== null,
                parent: holder === null ? null : String(holder.value().parent().orElse(null)),
                criteria: holder === null ? 0 : holder.value().criteria().size()
            }
        }
        console.info('ATMX_DUNGEONS_TREE ' + JSON.stringify(state))
    } catch (error) {
        console.error('ATMX_DUNGEONS_FAIL ' + error)
    }
})
