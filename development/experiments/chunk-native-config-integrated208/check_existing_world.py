"""Read-only check of load precedence for the five dedicated native chunk settings."""

import argparse
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[3]
SETTINGS = {
    "aeinfinitybooster-common.toml": ("general", "chunkLoadingEnabled"),
    "mahoutsukai-server.toml": ("familiar", "summon familiar", "FAMILIAR_CHUNKLOADS"),
    "naturesaura-common.toml": ("features", "chunkLoader"),
    "neovitae-server.toml": ("sanguine_crafter", "chunk_loading"),
    "rftoolsbuilder-server.toml": ("builder", "quarryChunkloads"),
}


def effective_configs(instance, world):
    if instance.resolve(strict=True) != instance or not instance.is_dir() or not instance.is_relative_to(ROOT):
        raise ValueError("Use an ordinary instance directory in the project workspace")
    if world.resolve(strict=True) != world or not world.is_dir() or world.parent != instance:
        raise ValueError("Use the existing world directory directly under that instance")
    result = {}
    for filename, keys in SETTINGS.items():
        override = world / "serverconfig" / filename
        path = (override if filename.endswith("-server.toml") and (override.exists() or override.is_symlink())
                else instance / "config" / filename)
        if path.resolve() != path or path.is_symlink():
            raise ValueError(f"Linked config path: {path}")
        value = None
        if path.exists():
            if not path.is_file():
                raise ValueError(f"Expected an ordinary config file: {path}")
            value = tomllib.loads(path.read_text(encoding="utf-8"))
            for key in keys:
                value = value.get(key) if isinstance(value, dict) else None
        result[filename] = path, value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance", type=Path, help="Dedicated server instance path under the project")
    parser.add_argument("world", help="Name of the world directory under the instance")
    args = parser.parse_args()
    world = Path(args.world)
    if world.name != args.world or world.is_absolute() or args.world in ("", ".", ".."):
        parser.error("Specify one existing world directory name")
    instance = args.instance.absolute()
    try:
        configs = effective_configs(instance, instance / world)
    except (OSError, ValueError) as error:
        parser.exit(2, f"BLOCKED {error}\n")
    for filename, (path, value) in configs.items():
        status = "PASSED" if value is False else "MIGRATION REQUIRED"
        print(f"{status} {path} [{'.'.join(SETTINGS[filename])}]")
    if any(value is not False for _, value in configs.values()):
        parser.exit(1, "The effective configuration must explicitly set every hold to false.\n")


if __name__ == "__main__":
    main()
