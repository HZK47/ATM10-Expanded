"""Stage the Data Center tutorial in a fresh quest-only test instance."""
import argparse
import re
from zipfile import ZipFile

from build_release import CLIENT, ROOT, SERVER, TUTORIAL
from render_hnn_quest_tutorial import CHAPTER, LANG, render_tutorial


def generated_tutorial():
    with ZipFile(SERVER) as server, ZipFile(CLIENT) as client:
        original = server.read(LANG)
        chapter = server.read(CHAPTER)
        if client.read("overrides/" + LANG) != original or client.read("overrides/" + CHAPTER) != chapter:
            raise ValueError("The original client and server HNN chapters differ")
    return render_tutorial(original, chapter, TUTORIAL.read_bytes()), chapter



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-quest-tutorial-[a-z0-9-]+", args.instance):
        parser.error("Choose a fresh isolated quest tutorial instance")
    instance = ROOT / "testing" / args.instance
    if instance.resolve() != instance or instance.exists():
        raise ValueError("Use a fresh isolated workspace directory")
    translated, chapter = generated_tutorial()
    for relative, content in ((LANG, translated), (CHAPTER, chapter)):
        target = instance / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(content)
    print("Generated the authored English tutorial and preserved the exact original quest chapter.")


if __name__ == "__main__":
    main()