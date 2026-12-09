"""Write independently selectable candidate-plan fragments from the verified component receipts.

Reads testing/claude-native-chunk-provider-closure/<component>/verification.json and writes one plan per component
into this folder. Each fragment can be merged on its own; none depends on another. The parent is the base
Integrated.209 pair; the same fragment applies to the mobility, skyfall and stellar variants because every provider
pin is identical in all four locks (checked by each component's build.py).

    py -3.13 -B development/experiments/claude-native-chunk-provider-closure/proposed-plans/make_plans.py
"""
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANE = HERE.parent
ROOT = LANE.parents[2]
OUT = ROOT / "testing/claude-native-chunk-provider-closure"
PARENT = {
    "version": "0.1.0-dev.integrated.209",
    "client_sha256": "6856eb355909340e2235cacb6f2023bf05da46acf478018123c53e92f4dcea6f",
    "server_sha256": "ede209c78f0ce974bed27c058dc1469f8c26e72b4b5d91ac4267ca2265b53f9b",
}
# component: (title, requires {mod_id: reference version}, compiled mod_id or None, overlays [(file name, destination, side)])
COMPONENTS = {
    "ae2-spatial-anchor-hold": ("AE2 Spatial Anchor Ticket Hold", {"ae2": "19.2.19"}, "atmxae2anchorhold", []),
    "compactmachines-chunkloader-hold": ("Compact Machines Chunkloader Upgrade Hold",
                                         {"compactmachines": "7.0.81"}, "atmxcmchunkhold", []),
    "stevescarts-chunkloader-hold": ("Steve's Carts Chunk Loader Hold", {"stevescarts": "1.2.18"},
                                     "atmxsccartchunkhold", []),
    "pneumaticcraft-chunkloader-hold": ("PneumaticCraft Chunkloader Upgrade Hold", {"pneumaticcraft": "8.2.24"},
                                        "atmxpncchunkhold", []),
    "ars-additions-ritual-hold": ("Ars Additions Chunk Loading Ritual Hold",
                                  {"ars_additions": "1.21.1-21.3.0", "ars_nouveau": "5.13.5"},
                                  "atmxarsaddchunkhold", []),
    "goety-block-loader-hold": ("Goety Block Loader Hold", {"goety": "3.2.3"}, "atmxgoetyblockhold", []),
    "goety-servant-config": ("Goety Servant Chunk Loading Configuration", {"goety": "3.2.3"}, None,
                             [("goety-mobs.toml", "config/goety/goety-mobs.toml", "server")]),
    "minecolonies-forceload-config": ("MineColonies Colony Force-Load Configuration",
                                      {"minecolonies": "1.1.1420-1.21.1-snapshot"}, None,
                                      [("minecolonies-server.toml", "defaultconfigs/minecolonies-server.toml", "server")]),
}


OVERLAY_PINS = {}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def receipt(component):
    path = OUT / component / "verification.json"
    require(path.is_file(), f"Build the component first: {component}")
    return json.loads(path.read_text(encoding="utf-8"))


def overlay_source(component, name):
    matches = [p for p in (LANE / component).rglob(name) if "build" not in p.parts]
    require(len(matches) == 1, f"Expected one overlay source {name} in {component}: {matches}")
    return matches[0]


def plan(component):
    title, requires, mod_id, overlays = COMPONENTS[component]
    data = receipt(component)
    outputs = data["outputs_sha256"]
    entry = {"requires": requires}
    if mod_id:
        jars = [name for name in outputs if name.endswith(".jar")]
        require(len(jars) == 1, f"Expected one artifact for {component}")
        path = OUT / component / jars[0]
        require(sha256(path.read_bytes()).hexdigest() == outputs[jars[0]], f"Artifact differs from receipt: {path}")
        entry["compiled"] = [{
            "mod_id": mod_id, "version": "0.1.0", "side": "server",
            "path": path.relative_to(ROOT).as_posix(), "sha256": outputs[jars[0]],
            "source": (LANE / component).relative_to(ROOT).as_posix(),
        }]
    if overlays:
        entry["overlays"] = []
        for name, destination, side in overlays:
            source = overlay_source(component, name)
            digest = sha256(source.read_bytes()).hexdigest()
            if name in outputs:
                require(outputs[name] == digest, f"Overlay source differs from its verified output: {source}")
            # build_candidate only accepts a "sha256" key for testing/ sources; the pin lives in index.json.
            entry["overlays"].append({"source": source.relative_to(ROOT).as_posix(),
                                      "destination": destination, "side": side})
            OVERLAY_PINS[source.relative_to(ROOT).as_posix()] = digest
    return {"name": f"ATM10 Expanded {title}", "parent": PARENT, "components": {component: entry}}


def main():
    index = {}
    for component in COMPONENTS:
        payload = (json.dumps(plan(component), indent=2) + "\n").encode()
        target = HERE / f"{component}.json"
        target.write_bytes(payload)
        index[component] = sha256(payload).hexdigest()
        print(target.relative_to(ROOT).as_posix(), index[component])
    index = {"plans_sha256": index, "overlay_sources_sha256": OVERLAY_PINS}
    (HERE / "index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
