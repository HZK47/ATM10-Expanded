// ATM10 Expanded REPL-03: close three positive-return recycling loops. See README.md in
// development/experiments/claude-lead216-repl03. Only the item routes named below change.
// BEGIN-DATA
const ATMX_REPL03 = {
  "remove": [
    "actuallyadditions:laser/prismarine_shard",
    "utilitarian:utility/ice",
    "utilitarian:utility/packed_ice"
  ],
  "replace": {
    "alltheores:crushing/cinnabar/from_gem": {
      "type": "actuallyadditions:crushing",
      "ingredient": {
        "tag": "c:gems/cinnabar"
      },
      "result": [
        {
          "result": {
            "count": 1,
            "id": "alltheores:cinnabar_dust"
          }
        }
      ]
    },
    "alltheores:crushing/fluorite/from_gem": {
      "type": "actuallyadditions:crushing",
      "ingredient": {
        "tag": "c:gems/fluorite"
      },
      "result": [
        {
          "result": {
            "count": 1,
            "id": "alltheores:fluorite_dust"
          }
        }
      ]
    },
    "alltheores:crushing/peridot/from_gem": {
      "type": "actuallyadditions:crushing",
      "ingredient": {
        "tag": "c:gems/peridot"
      },
      "result": [
        {
          "result": {
            "count": 1,
            "id": "alltheores:peridot_dust"
          }
        }
      ]
    },
    "alltheores:crushing/ruby/from_gem": {
      "type": "actuallyadditions:crushing",
      "ingredient": {
        "tag": "c:gems/ruby"
      },
      "result": [
        {
          "result": {
            "count": 1,
            "id": "alltheores:ruby_dust"
          }
        }
      ]
    },
    "alltheores:crushing/sapphire/from_gem": {
      "type": "actuallyadditions:crushing",
      "ingredient": {
        "tag": "c:gems/sapphire"
      },
      "result": [
        {
          "result": {
            "count": 1,
            "id": "alltheores:sapphire_dust"
          }
        }
      ]
    }
  }
};
// END-DATA

ServerEvents.recipes(event => {
    ATMX_REPL03.remove.forEach(id => event.remove({ id: id }));
    Object.keys(ATMX_REPL03.replace).forEach(id => {
        event.remove({ id: id });
        event.custom(ATMX_REPL03.replace[id]).id(id);
    });
});
