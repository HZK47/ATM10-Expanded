ServerEvents.recipes(event => {
  event.remove({ id: 'ironfurnaces:generator_blasting/diamond' })
  event.remove({ id: 'ironfurnaces:generator_blasting/emerald' })
  event.remove({ id: 'ironfurnaces:generator_blasting/netherite_ingot' })
  event.remove({ id: 'ironfurnaces:generator_blasting/nether_star' })
})
