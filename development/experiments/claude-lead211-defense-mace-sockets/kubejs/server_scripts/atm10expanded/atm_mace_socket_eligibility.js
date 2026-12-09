// GEAR-01: the three Allthemodium maces join the existing tiered Sigil of Socketing limits.
// AllTheModium 3.2.1 registers them as MaceItem subclasses with positive tiered attack damage,
// so Apotheosis 8.9.0 already classifies them as melee weapons. The caps stay in the one
// sigil recipe owned by apotheosis-socket-progression (4, 6 and 8 weapon sockets).
// Each mace upgrade is a vanilla smithing transform, which keeps the stored sockets and gems.
ServerEvents.tags('item', event => {
    event.add('atmxsocketprogression:allthemodium_weapons', 'allthemodium:allthemodium_mace')
    event.add('atmxsocketprogression:vibranium_weapons', 'allthemodium:vibranium_mace')
    event.add('atmxsocketprogression:unobtainium_weapons', 'allthemodium:unobtainium_mace')
})
