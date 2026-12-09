// ATM10 Expanded REPL-03 part B: close four positive-return recycling loops (sponge, blaze powder,
// Venus Sandstone, MoreRed plates). See README.md in development/experiments/claude-lead216-repl03-b.
// BEGIN-DATA
const ATMX_REPL03B = {
  "remove": [],
  "replace": {
    "create_aquatic_ambitions:channeling/wet_sponge_revival": {
      "type": "create_aquatic_ambitions:channeling",
      "ingredients": [
        {
          "item": "minecraft:sponge"
        }
      ],
      "results": [
        {
          "id": "minecraft:wet_sponge"
        }
      ]
    },
    "integrateddynamics:mechanical_squeezer/convenience/minecraft_blaze_powder": {
      "type": "integrateddynamics:mechanical_squeezer",
      "input_item": {
        "item": "minecraft:blaze_rod"
      },
      "output_items": [
        {
          "item": {
            "id": "minecraft:blaze_powder",
            "count": 4
          }
        }
      ],
      "duration": 40
    },
    "ad_astra:venus_sandstone": {
      "type": "minecraft:crafting_shaped",
      "category": "misc",
      "key": {
        "#": {
          "item": "ad_astra:venus_sand"
        }
      },
      "pattern": [
        "##",
        "##"
      ],
      "result": {
        "count": 2,
        "id": "ad_astra:venus_sandstone"
      }
    },
    "morered:stone_plate": {
      "type": "minecraft:crafting_shaped",
      "category": "building",
      "key": {
        "#": {
          "tag": "c:slabs/smooth_stone"
        }
      },
      "pattern": [
        "###"
      ],
      "result": {
        "count": 9,
        "id": "morered:stone_plate"
      }
    },
    "morered:stone_plate_from_smooth_stone_slab_stonecutting": {
      "type": "minecraft:stonecutting",
      "ingredient": {
        "tag": "c:slabs/smooth_stone"
      },
      "result": {
        "count": 3,
        "id": "morered:stone_plate"
      }
    }
  }
};
// END-DATA

ServerEvents.recipes(event => {
    ATMX_REPL03B.remove.forEach(id => event.remove({ id: id }));
    Object.keys(ATMX_REPL03B.replace).forEach(id => {
        event.remove({ id: id });
        event.custom(ATMX_REPL03B.replace[id]).id(id);
    });
});
