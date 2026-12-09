// GRID-03: the Nitro Energy Cell is the Advanced supercapacitor unit (100 GFE, 1 GFE/t).
// Its native recipe (12 Nitro crystals and two Spirited cells) is far too cheap for that class.
// Cost now follows the Addon ladder: Spirited cell -> Radiant cell (10 GFE) -> Nitro cell (100 GFE, fast).
// The Radiant cell took a Nitro cell as its precursor, so it takes a Spirited cell instead (no recipe cycle).
ServerEvents.recipes(event => {
  if (!Platform.isLoaded('powah') || !Platform.isLoaded('powahaddon')) {
    return
  }

  event.remove({ id: 'powahaddon:energy_cell_radiant' })
  event.shaped('powahaddon:energy_cell_radiant', ['BNB', 'CDC', 'BNB'], {
    B: 'powahaddon:crystal_radiant',
    N: 'powahaddon:crystal_radiant',
    C: 'powah:energy_cell_spirited',
    D: 'powah:dielectric_casing'
  }).id('powahaddon:energy_cell_radiant')

  event.remove({ id: 'powah:crafting/energy_cell_nitro' })
  event.shaped('powah:energy_cell_nitro', ['BNB', 'CDC', 'BNB'], {
    B: 'powahaddon:crystal_astral',
    N: 'powah:capacitor_nitro',
    C: 'powahaddon:energy_cell_radiant',
    D: 'powah:dielectric_casing'
  }).id('powah:crafting/energy_cell_nitro')
})
