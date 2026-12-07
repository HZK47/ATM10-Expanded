"""Prepare the native English quest table for a verified navigation deployment."""
import subprocess
from datetime import datetime
from pathlib import Path

from audit_original_quests import ftb_classpath
from build_release import ROOT, sha256
from migrate_hnn_quest_tutorial import COMBINED_LANG
from navigation_groups import GROUPS
from smoke_server import JAVA
from stage_quest_navigation import TRANSLATION

FIXTURE = Path(__file__).with_name("fixtures") / "MergeQuestNavigation.java"
NAVIGATION_MERGED = TRANSLATION + "_merged"


def prepare_table(runtime, tested, backup, group):
    if sha256(runtime / COMBINED_LANG) != sha256(backup / COMBINED_LANG):
        raise ValueError("The running quest translation differs from the stopped backup")
    table = ROOT / "testing" / f"navigation-migration-{datetime.now():%Y%m%d-%H%M%S-%f}"
    if table.resolve() != table:
        raise ValueError("The navigation migration workspace must be a direct project test directory")
    table.mkdir()
    compiled = table / "en_us.snbt"
    classpath, _ = ftb_classpath(runtime)
    java_args = table / "java.args"
    paths = (FIXTURE, tested / NAVIGATION_MERGED, backup / COMBINED_LANG,
             tested / COMBINED_LANG, compiled, backup / GROUPS, tested / GROUPS)
    path_args = " ".join(f'"{path.as_posix()}"' for path in paths)
    java_args.write_text(f'-Xms32M -Xmx256M --class-path "{classpath}" {path_args} {group}\n', encoding="utf-8")
    with (table / "verification.log").open("xb") as output:
        subprocess.run([str(JAVA), "@" + str(java_args)], cwd=table, stdout=output, stderr=subprocess.STDOUT, check=True)
    print(f"Verified FTB table extension in {table.relative_to(ROOT).as_posix()}")
    return compiled.read_bytes()
