"""Stage the authored Modular Routers XP tutorial using the local ATM10 archive."""
import argparse
import re
from zipfile import ZipFile

from build_release import CLIENT, ROOT, SERVER
from render_router_xp_tutorial import ASSET, CHAPTER, LANG, render_tutorial

SOURCE = ROOT / "development/content/quests" / ASSET


def stage(instance):
    with ZipFile(SERVER) as server, ZipFile(CLIENT) as client:
        lang, chapter = server.read(LANG), server.read(CHAPTER)
        if client.read("overrides/" + LANG) != lang or client.read("overrides/" + CHAPTER) != chapter:
            raise ValueError("The original client and server Modular Routers quests differ")
    translated = render_tutorial(lang, chapter, SOURCE.read_bytes())
    for relative, source in (("original-lang.snbt", lang), (CHAPTER, chapter), (LANG, translated)):
        path = instance / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as output:
            output.write(source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-router-xp-tutorial-[a-z0-9-]+", args.instance):
        parser.error("Use a fresh isolated XP tutorial directory")
    instance = ROOT / "testing" / args.instance
    if instance.exists() or instance.resolve() != instance:
        raise ValueError("The tutorial stage must be a new local fixture")
    stage(instance)


if __name__ == "__main__":
    main()
