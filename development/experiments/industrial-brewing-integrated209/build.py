"""Verify and select six native second-pass brews against exact Integrated.209 packages."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tomllib
from io import BytesIO
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EXPERIMENTS = HERE.parent
AUTHORED = EXPERIMENTS / 'claude-wave-magic/industrial-concentrates'
AUTHORED_BUILD = ROOT / 'testing/claude-wave-magic/industrial-concentrates'
OUT = ROOT / 'testing/industrial-brewing-integrated209-build'
sys.path[:0] = [str(ROOT / 'development/tools'), str(EXPERIMENTS / 'preview-migration')]

from build_candidate import checked_jar, load_plan, require_baseline
from build_release import encode_json, locked_jars, locked_overlays
from preflight import digest, read_package

PLAN = 'integrated-development-candidate-209'
VERSION = '0.1.0-dev.integrated.209'
MOD = 'atmxindustrialbrewing'
OWNER = 'industrial-brewing-transactions'
GUIDE = 'industrial-concentrates'
MODES = {'': '', '-stellar-1': '-stellar.1', '-mobility-1': '-mobility.1', '-skyfall-1': '-skyfall.1'}
META = 'META-INF/neoforge.mods.toml'
AUTHORED_RECEIPT = 'aa70946e80d8ac4236bd9a306938a05f6c0a7d2bb39d55d43de4ca51371763da'


def need(condition, message):
    if not condition:
        raise ValueError(message)


def freeze(path, payload):
    if path.exists():
        need(path.read_bytes() == payload, f'Existing receipt changed: {path}')
    else:
        with path.open('xb') as stream:
            stream.write(payload)


def checked(path, expected):
    raw = path.read_bytes()
    need(digest(raw) == expected, f'Changed build input: {path}')
    return raw


def verify_jar(previous, current, authored):
    with ZipFile(BytesIO(previous)) as old, ZipFile(BytesIO(current)) as new:
        names = old.namelist()
        need(len(set(names)) == len(names) and set(names) == set(new.namelist()), 'Jar member set changed')
        changed = sorted(name for name in names if old.read(name) != new.read(name))
        need(changed == sorted(authored['changed_jar_members']), 'Only the catalog and version may change')
        before = tomllib.loads(old.read(META).decode())
        after = tomllib.loads(new.read(META).decode())
        original_mod, = before['mods']
        successor_mod, = after['mods']
        need((original_mod['modId'], successor_mod['modId']) == (MOD, MOD), 'Changed provider identity')
        need((original_mod['version'], successor_mod['version']) == ('0.1.9', '0.1.10'), 'Wrong version transition')
        original_mod['version'] = successor_mod['version']
        need(before == after, 'Changed NeoForge metadata or dependency ranges')


def main():
    receipt_raw = checked(AUTHORED_BUILD / 'verification.json', AUTHORED_RECEIPT)
    authored = json.loads(receipt_raw)
    need(authored['side'] == 'DEDICATED_SERVER' and authored['detached_fixture'].startswith('PASS sixteen exact saved IDs'),
         'Detached native mixer or saved ID check did not pass')
    for name, pin in authored['source_sha256'].items():
        checked(AUTHORED / name, pin)
    artifact = AUTHORED_BUILD / authored['artifact']
    current = checked(artifact, authored['artifact_sha256'])
    checked_jar(artifact, MOD, '0.1.10', authored['artifact_sha256'])
    guide_path = HERE / 'industrial_concentrates.json'
    guide = json.loads((AUTHORED / authored['proposed_shared_guide']).read_bytes())
    guide['pages'][0]['text'] = ('Load plain drinkable Potions of Strength, Healing, Swiftness or Night Vision into the input barrels. '
                                'You can brew these bottles in this station or elsewhere. Put one Glowstone Dust or Redstone Dust '
                                'in the reagent slot for each group of up to six bottles.')
    guide['pages'][3]['text'] = ('Stop the server and back up the world and config. Append the six new potion IDs to enabledRecipes '
                                'in the world serverconfig/atmx-industrial-brewing-server.toml if present, '
                                'or in the root config file otherwise. Preserve the entries you already use.')
    new_ids = ('strong_strength', 'long_strength', 'strong_healing', 'strong_swiftness', 'long_swiftness', 'long_night_vision')
    guide['pages'].append({'type': 'patchouli:text', 'title': 'Recipe IDs in the config',
                           'text': ', '.join('minecraft:' + name for name in new_ids) + '.'})
    guide_raw = encode_json(guide)
    freeze(guide_path, guide_raw)
    guide_definition = {'depends_on': ['field-manual', OWNER],
                        'requires': {'kubejs': '2101.7.2-build.381'},
                        'overlays': [{'source': guide_path.relative_to(ROOT).as_posix(),
                                      'destination': authored['proposed_shared_guide']}]}
    profile_evidence, replacements = {}, {}
    for mode, suffix in MODES.items():
        profile, name = VERSION + suffix, PLAN + mode
        package = read_package(ROOT / 'testing/packaged-candidates' / profile)
        receipt = json.loads((ROOT / f'reference/audits/{name}.json').read_bytes())
        need(receipt['archive_sha256'] == package.sums and receipt['shared_lock_sha256'] == digest(package.lock_bytes), profile)
        old = load_plan(name)['components'][OWNER]
        row, = old['compiled']
        need(row['mod_id'] == MOD and row['side'] == 'server' and row['sha256'] == authored['replaced_sha256'], profile)
        jars = locked_jars(package.lock)
        need(jars.get(authored['replaced']) == authored['replaced_sha256'], profile)
        with ZipFile(package.directory / 'ATM10-Expanded-Server.zip') as server:
            previous = server.read('overlay/mods/' + authored['replaced'])
            need(digest(previous) == authored['replaced_sha256'], profile)
            verify_jar(previous, current, authored)
        planned = deepcopy(old)
        planned['compiled'][0].update(version='0.1.10', path=artifact.relative_to(ROOT).as_posix(),
                                      sha256=authored['artifact_sha256'], source=AUTHORED.relative_to(ROOT).as_posix())
        require_baseline(planned, jars)
        require_baseline(guide_definition, jars)
        need(set(guide_definition['depends_on']) <= set(package.lock['development_candidate']['components']), profile)
        need(authored['proposed_shared_guide'] not in locked_overlays(package.lock, 'server'), profile)
        replacements[name] = {OWNER: {'previous_sha256': digest(encode_json(old)), 'definition': planned}}
        profile_evidence[profile] = {'archive_sha256': package.sums, 'shared_lock_sha256': digest(package.lock_bytes)}
    proposal = encode_json({'status': 'UNSELECTED', 'profiles': replacements, 'components': {GUIDE: guide_definition}})
    result = {'status': 'STATIC_HANDOFF_PASSED', 'profiles': profile_evidence,
              'proposal_sha256': digest(proposal), 'authored_receipt_sha256': AUTHORED_RECEIPT,
              'artifact_sha256': authored['artifact_sha256'], 'native_fixture': authored['detached_fixture'],
              'new_recipe_ids': ['minecraft:' + name for name in new_ids], 'guide_sha256': digest(guide_raw),
              'source_sha256': {name: digest((HERE / name).read_bytes()) for name in ('build.py', 'README.md', guide_path.name)},
              'minecraft_launched': False}
    OUT.mkdir(parents=True, exist_ok=True)
    freeze(OUT / 'component-proposal.json', proposal)
    freeze(OUT / 'verification.json', encode_json(result))
    print('PASS native controller parity and six optional second-pass mixes on all four exact Integrated.209 profiles.')


if __name__ == '__main__':
    main()
