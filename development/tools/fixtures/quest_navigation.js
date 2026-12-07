// Verify that the server sees each link as an alias for the existing quest.
const NavigationQuestFile = Java.loadClass('dev.ftb.mods.ftbquests.quest.ServerQuestFile')
const NavigationKey = Java.loadClass('dev.ftb.mods.ftbquests.quest.translation.TranslationKey')
const NavigationTeam = Java.loadClass('dev.ftb.mods.ftbquests.quest.TeamData')
const NavigationUUID = Java.loadClass('java.util.UUID')
let navigationMeasured = false

function navigationTitle(translations, object) {
    var title = translations.getStringTranslation(object, 'en_us', NavigationKey.TITLE)
    if (title.isEmpty()) throw new Error('Missing English title for ' + object.getCodeString())
    return String(title.get())
}

ServerEvents.tick(event => {
    if (navigationMeasured) return
    var instance = NavigationQuestFile.getInstance()
    if (instance.isEmpty()) return
    navigationMeasured = true
    try {
        var file = instance.get()
        var translations = file.getTranslationManager()
        var team = new NavigationTeam(NavigationUUID.randomUUID(), file, 'Disposable Navigation Fixture')
        var groups = file.getChapterGroups().iterator()
        while (groups.hasNext()) {
            var group = groups.next()
            if (String(group.getCodeString()) !== navigationExpectedGroup) continue
            var title = navigationTitle(translations, group)
            var chapters = group.getChapters().iterator()
            var result = {group: navigationExpectedGroup, title: title, chapters: []}
            while (chapters.hasNext()) {
                var chapter = chapters.next()
                var links = chapter.getQuestLinks().iterator()
                var entry = {id: String(chapter.getCodeString()),
                    title: navigationTitle(translations, chapter),
                    visible_at_start: chapter.isVisible(team), original_links: {}, quests: chapter.getQuests().size()}
                while (links.hasNext()) {
                    var link = links.next()
                    var destination = link.getQuest()
                    if (destination.isEmpty()) throw new Error('Unresolved link ' + link.getCodeString())
                    var target = destination.get()
                    if (String(target.getCodeString()) !== String(link.getRelatedQuest().getCodeString())) {
                        throw new Error('Quest link target changed')
                    }
                    entry.original_links[String(link.getCodeString())] = String(target.getCodeString())
                }
                result.chapters.push(entry)
            }
            console.info('ATMX_QUEST_NAVIGATION ' + JSON.stringify(result))
            return
        }
        throw new Error('Navigation chapter group was not loaded')
    } catch (error) {
        console.error('ATMX_QUEST_NAVIGATION_FAIL ' + error)
    }
})
