"""Verify the staged experience-fluid datapack in one disposable ATM10 server."""
import argparse
import json
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

from smoke_server import Console, READY, ROOT, SAVE, poll_fixture, settings

EXPERIMENT = ROOT / "development" / "experiments" / "xp-fluid-interop"
FIXTURE = Path(__file__).with_name("fixtures") / "xp_fluids.js"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--port", required=True, type=int)
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-xp-fluids-[a-z0-9-]+", args.name):
        parser.error("Use a new expanded-xp-fluids-* instance")
    evidence = ROOT / "benchmarks" / args.name
    evidence.mkdir(exist_ok=False)
    instance = ROOT / "testing" / args.name
    result = {"scope": "OpenLoader datapack and exact installed CEI XP conversion helpers", "authenticated_players": 0}
    server = None
    log = evidence / "server.console.log"
    try:
        subprocess.run(
            [sys.executable, "-B", str(Path(__file__).with_name("stage_server.py")), args.name, "--port", str(args.port)],
            check=True,
        )
        relative = Path("config/openloader/packs/atmx_xp_fluid_compat")
        shutil.copytree(EXPERIMENT / relative, instance / relative)
        with (instance / "kubejs/server_scripts/atmx_xp_test_only.js").open("xb") as stream:
            stream.write(FIXTURE.read_bytes())
        server = Console(instance, log)
        result["ready"] = server.wait_for(READY, 520)
        with socket.create_connection(("127.0.0.1", int(settings(instance)["server-port"])), timeout=5):
            pass
        server.command("execute in minecraft:overworld run forceload add 0 0")
        poll_fixture(server, "ATMX_XP_CHUNK_READY", "if loaded 1 200 1")
        server.command("execute in minecraft:overworld run setblock 1 200 1 minecraft:gold_block")
        result["fixture"] = server.wait_for(r"ATMX_XP_(PASS|FAIL):", 90)
        if "ATMX_XP_PASS" not in result["fixture"]:
            raise AssertionError(result["fixture"])
        server.command("save-all flush")
        result["saved"] = server.wait_for(SAVE, 120)
        server.stop()
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
        result["fluids"] = [line.split("ATMX_XP_FLUID ", 1)[1] for line in lines if "ATMX_XP_FLUID " in line]
        result["stale_id_errors"] = [
            line for line in lines if "DataMapLoader" in line
            and ("enderio:xpjuice" in line or "reliquary:xp_juice_still" in line)
        ]
        if len(result["fluids"]) != 7 or result["stale_id_errors"]:
            raise AssertionError("Expected seven native mappings and neither stale-ID error")
        result["status"] = "PASSED"
        print(result["fixture"], flush=True)
    except Exception as error:
        result["status"] = "FAILED"
        result["reason"] = str(error)
        raise
    finally:
        if server is not None:
            server.close()
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
