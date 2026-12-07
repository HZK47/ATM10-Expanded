// Read the actual server quest object and merged translations.
const TutorialFile = Java.loadClass('dev.ftb.mods.ftbquests.quest.ServerQuestFile')
const TutorialKey = Java.loadClass('dev.ftb.mods.ftbquests.quest.translation.TranslationKey')
let tutorialMeasured = false

ServerEvents.tick(event => {
    if (tutorialMeasured) return
    var optional = TutorialFile.getInstance()
    if (optional.isEmpty()) return
    tutorialMeasured = true
    try {
        var file = optional.get()
        var chapters = file.getAllChapters().iterator()
        var quest = null
        while (chapters.hasNext() && quest === null) {
            var quests = chapters.next().getQuests().iterator()
            while (quests.hasNext()) {
                var item = quests.next()
                if (String(item.getCodeString()) === '3F3F3174BD9D03BD') {
                    quest = item
                    break
                }
            }
        }
        if (quest === null) throw new Error('The existing Data Center quest did not load')
        var translations = file.getTranslationManager()
        var title = String(translations.getStringTranslation(quest, 'en_us', TutorialKey.TITLE).orElseThrow())
        var lines = translations.getStringListTranslation(quest, 'en_us', TutorialKey.QUEST_DESC).orElseThrow()
        var iterator = lines.iterator()
        var description = []
        while (iterator.hasNext()) description.push(String(iterator.next()))
        console.info('ATMX_HNN_QUEST ' + JSON.stringify({
            id: String(quest.getCodeString()), title: title,
            tasks: quest.getTasks().size(), rewards: quest.getRewards().size(), lines: description
        }))
    } catch (error) {
        console.error('ATMX_HNN_QUEST_FAIL ' + error)
    }
})