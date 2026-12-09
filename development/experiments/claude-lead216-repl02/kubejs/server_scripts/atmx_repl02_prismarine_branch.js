// ATM10 Expanded REPL-02: close the Prismarine-fed Quartz and Lapis branch. See README.md in
// development/experiments/claude-lead216-repl02. Generators, Clay and Prismarine sources are unchanged.
// BEGIN-DATA
const ATMX_REPL02 = {
  "remove": [],
  "replace": {
    "create:crushing/prismarine_crystals": {
      "type": "create:crushing",
      "ingredients": [
        {
          "item": "minecraft:prismarine_crystals"
        }
      ],
      "processing_time": 150,
      "results": [
        {
          "chance": 0.1,
          "count": 2,
          "id": "minecraft:glowstone_dust"
        }
      ]
    },
    "create_aquatic_ambitions:crushing/prismarine_to_lapis": {
      "type": "create:crushing",
      "ingredients": [
        {
          "item": "minecraft:prismarine"
        }
      ],
      "processing_time": 150,
      "results": [
        {
          "chance": 0.05,
          "id": "minecraft:lapis_lazuli"
        },
        {
          "chance": 0.75,
          "id": "create:experience_nugget"
        }
      ]
    },
    "create_aquatic_ambitions:crushing/prismarine_bricks_to_lapis_and_copper": {
      "type": "create:crushing",
      "ingredients": [
        {
          "item": "minecraft:prismarine_bricks"
        }
      ],
      "processing_time": 150,
      "results": [
        {
          "chance": 0.1,
          "id": "minecraft:lapis_lazuli"
        },
        {
          "count": 2,
          "id": "create:experience_nugget"
        },
        {
          "chance": 0.5,
          "id": "create:experience_nugget"
        },
        {
          "chance": 0.125,
          "id": "create:copper_nugget"
        }
      ]
    }
  }
};
// END-DATA

ServerEvents.recipes(event => {
    ATMX_REPL02.remove.forEach(id => event.remove({ id: id }));
    Object.keys(ATMX_REPL02.replace).forEach(id => {
        event.remove({ id: id });
        event.custom(ATMX_REPL02.replace[id]).id(id);
    });
});
