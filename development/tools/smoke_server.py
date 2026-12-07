"""Verify ready, live save, graceful shutdown and persistence in a disposable server."""
import argparse
import contextlib
import json
import re
import socket
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JAVA = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin/java.exe")
LOADER_ARGS = "libraries/net/neoforged/neoforge/21.1.266/win_args.txt"
READY = r'Server thread/INFO.*Done \([0-9.]+s\)! For help'
SAVE = r"Saved the game"
ALL_SAVED = r"All dimensions are saved"
FIXTURE = "0 200 0"
BLOCK = "minecraft:diamond_block"


def settings(instance):
    return dict(
        line.split("=", 1)
        for line in (instance / "server.properties").read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#") and "=" in line
    )


class Console:
    def __init__(self, instance, log_path):
        self.instance = instance
        self.log_path = log_path
        self.started = time.monotonic()
        with log_path.open("wb") as output:
            self.process = subprocess.Popen(
                [str(JAVA), "-Djava.io.tmpdir=tmp", "@user_jvm_args.txt", f"@{LOADER_ARGS}", "nogui"],
                cwd=instance, stdin=subprocess.PIPE, stdout=output, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        self.reader = log_path.open("rb")

    def command(self, command):
        self.process.stdin.write((command + "\n").encode("ascii"))
        self.process.stdin.flush()

    def wait_for(self, pattern, timeout):
        matcher = re.compile(pattern)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            position = self.reader.tell()
            line = self.reader.readline()
            if line.endswith(b"\n"):
                rendered = line.decode("utf-8", errors="replace").strip()
                if matcher.search(rendered):
                    return rendered
                continue
            self.reader.seek(position)
            if self.process.poll() is not None:
                raise RuntimeError(f"Server exited {self.process.returncode} before {pattern}. See {self.log_path}")
            time.sleep(0.2)
        raise TimeoutError(f"Timed out waiting for {pattern}. See {self.log_path}")

    def stop(self):
        self.command("stop")
        exit_code = self.process.wait(timeout=120)
        if exit_code != 0:
            raise RuntimeError(f"Graceful stop exited {exit_code}. See {self.log_path}")
        with self.log_path.open(encoding="utf-8", errors="replace") as stream:
            if not any(re.search(ALL_SAVED, line) for line in stream):
                raise RuntimeError(f"Shutdown save marker missing. See {self.log_path}")

    def close(self):
        try:
            if self.process.poll() is None:
                with contextlib.suppress(OSError):
                    self.command("stop")
                try:
                    self.process.wait(timeout=90)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=10)
        finally:
            self.reader.close()
            self.process.stdin.close()


def poll_fixture(console, marker, predicate):
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        console.command(f"execute in minecraft:overworld {predicate} run say {marker}")
        try:
            return console.wait_for(marker, 3)
        except TimeoutError:
            continue
    raise TimeoutError(f"Fixture {marker} did not verify")


def lifecycle(instance, measure_dir, run, port, fixture_item):
    log_path = measure_dir / f"{run}.console.log"
    server = Console(instance, log_path)
    try:
        ready_line = server.wait_for(READY, 520)
        ready_seconds = round(time.monotonic() - server.started, 2)
        with socket.create_connection(("127.0.0.1", port), timeout=5):
            pass
        print(f"{run} ready after {ready_seconds}s (PID {server.process.pid})", flush=True)
        server.command("execute in minecraft:overworld run forceload add 0 0")
        poll_fixture(server, "ATMX_SMOKE_CHUNK_READY", f"if loaded {FIXTURE}")
        if run == "first-boot":
            server.command(f"execute in minecraft:overworld run setblock {FIXTURE} {BLOCK}")
        fixture_line = poll_fixture(server, "ATMX_SMOKE_BLOCK_VERIFIED", f"if block {FIXTURE} {BLOCK}")
        item_line = None
        if fixture_item:
            chest = "1 200 0"
            if run == "first-boot":
                server.command(f"execute in minecraft:overworld run setblock {chest} minecraft:chest")
                server.command(f"execute in minecraft:overworld run item replace block {chest} container.0 with {fixture_item}")
            item_line = poll_fixture(
                server, "ATMX_SMOKE_ITEM_PERSISTED", f"if items block {chest} container.0 {fixture_item}"
            )
        save_start = time.monotonic()
        server.command("save-all flush")
        save_line = server.wait_for(SAVE, 120)
        save_seconds = round(time.monotonic() - save_start, 2)
        server.stop()
        print(f"{run} saved and exited cleanly", flush=True)
        return {
            "name": run, "console_log": log_path.relative_to(ROOT).as_posix(),
            "ready_seconds": ready_seconds, "ready_line": ready_line,
            "loopback_socket_connected": True, "persisted_fixture_evidence": fixture_line,
            "item_fixture_evidence": item_line,
            "save_seconds": save_seconds, "save_line": save_line, "graceful_exit_code": 0,
        }
    finally:
        server.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance", type=Path)
    parser.add_argument("--item", help="Exact additional item registry ID to persist through restart")
    parser.add_argument("--test-id", default="T-ENV-02")
    args = parser.parse_args()
    if args.item and not re.fullmatch(r"[a-z0-9_]+:[a-z0-9_./-]+", args.item):
        parser.error("Invalid registry identifier")
    instance = args.instance.resolve(strict=True)
    if instance.parent != ROOT / "testing":
        parser.error("Use a direct child of the project's disposable testing directory")

    config = settings(instance)
    expected = {
        "server-ip": "127.0.0.1", "online-mode": "true", "white-list": "true",
        "enforce-whitelist": "true", "enable-rcon": "false", "enable-query": "false",
        "max-players": "6", "level-name": "baseline-world",
    }
    if any(config.get(key) != value for key, value in expected.items()):
        parser.error("Private test server settings did not match the required fixture")
    port = int(config["server-port"])
    world = instance / config["level-name"]
    if any(item.is_file() for item in (world / "level.dat", world / "level.dat_old")):
        parser.error("Use a fresh world for this two-boot verification")
    if not (instance / LOADER_ARGS).is_file():
        parser.error("NeoForge runtime is missing")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", port))

    evidence = ROOT / "benchmarks" / instance.name
    evidence.mkdir(parents=True, exist_ok=True)
    result_path = evidence / "lifecycle.json"
    if result_path.exists():
        parser.error("Preserve existing lifecycle evidence before rerunning")
    result = {
        "test": args.test_id, "fixture_item": args.item, "workload": "isolated synthetic fixture; no authenticated clients",
        "instance": instance.relative_to(ROOT).as_posix(), "java": str(JAVA), "settings": config, "runs": [],
    }
    try:
        result["runs"].append(lifecycle(instance, evidence, "first-boot", port, args.item))
        if not (world / "level.dat").is_file():
            raise RuntimeError("Saved world level.dat is missing")
        result["runs"].append(lifecycle(instance, evidence, "restart", port, args.item))
        result["status"] = "PASSED"
    except Exception as exc:
        result["status"] = "FAILED"
        result["reason"] = str(exc)
        raise
    finally:
        result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
