"""Bind paid-lamp hooks to scheduler state instead of transformed local slot numbers."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_candidate import encode_json, hash_bytes, load_plan
from build_release import sha256, write_zip

PARENT = "integrated-development-candidate-219-3"
PLAN = "integrated-development-candidate-219-4"
RUNTIME = ROOT / "testing/server-0.1.0-dev.integrated.219.3"
OUT = ROOT / "testing/paid-lamp-mixin-219-4"
CLASS = "dev/atmx/chunk/redstone/mixin/LevelTicksPaidMixin.class"
EXTRAS_SHA = "f0c3e3c1ad835b80e70cb3f78359b71f107f74689523b4fb391f160ee487cfbf"


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one exact source anchor: {old}")
    return source.replace(old, new)


def updated_source():
    source = (HERE / "LevelTicksPaidMixin.java").read_text(encoding="utf-8")
    source = once(source, "import com.llamalad7.mixinextras.sugar.Local;",
                  "import dev.atmx.chunk.redstone.NativeTailDrain;\n"
                  "import it.unimi.dsi.fastutil.longs.Long2ObjectMap;\nimport java.util.List;")
    source = once(source, "    @Shadow @Final private Long2LongMap nextTickForContainer;",
                  "    @Shadow @Final private Long2LongMap nextTickForContainer;\n"
                  "    @Shadow @Final private Long2ObjectMap<LevelChunkTicks<T>> allContainers;\n"
                  "    @Shadow @Final private List<ScheduledTick<T>> alreadyRunThisTick;")
    source = once(source, """            @Local(index = 9) LevelChunkTicks<T> queue, @Local(index = 10) ScheduledTick<T> offered) {
        boolean ordinary = natural.call(predicate, key);
        if (!ordinary && PaidLampScheduler.allow((LevelTicks<?>) (Object) this, key, queue, offered)) {""",
                  """            long time) {
        boolean ordinary = natural.call(predicate, key);
        // Vanilla is at the predicate after verifying that the exact head is due.
        // Read the same container and head by key without binding transformed locals.
        var queue = allContainers.get(key);
        var offered = queue == null ? null : queue.peek();
        if (!ordinary && offered != null && offered.triggerTick() <= time
                && PaidLampScheduler.allow((LevelTicks<?>) (Object) this, key, queue, offered)) {""")
    source = once(source, """    private void atmx$settleNativeDispatch(BiConsumer<?, ?> consumer, Object pos, Object type, Operation<Void> nativeTick,
            @Local(index = 2) ScheduledTick<?> scheduled) {
        var scheduler""",
                  """    private void atmx$settleNativeDispatch(BiConsumer<?, ?> consumer, Object pos, Object type, Operation<Void> nativeTick) {
        // Vanilla records the exact polled tick immediately before invoking the consumer.
        var scheduled = alreadyRunThisTick.getLast();
        if (!scheduled.pos().equals(pos) || scheduled.type() != type) {
            throw new IllegalStateException("Native scheduled tick dispatch no longer matches its recorded tick");
        }
        var scheduler""")
    return source


def compile_class(predecessor):
    root = RUNTIME / "libraries"
    neo = root / "net/neoforged/neoforge/21.1.266"
    vanilla = next(root.glob("net/minecraft/server/*/*-srg.jar"))
    mixin = next(root.glob("net/fabricmc/sponge-mixin/*/*.jar"))
    prefix = "-DlegacyClassPath="
    loader = (neo / "win_args.txt").read_text(encoding="utf-8")
    paths = next(line.removeprefix(prefix) for line in loader.splitlines() if line.startswith(prefix))
    native = [(RUNTIME / item).resolve(strict=True) for item in paths.split(os.pathsep)]
    assert all(path.is_relative_to(root) for path in native)
    with ZipFile(neo / "neoforge-21.1.266-universal.jar") as archive:
        extras_bytes = archive.read("META-INF/jarjar/mixinextras-neoforge-0.5.5.jar")
    assert hashlib.sha256(extras_bytes).hexdigest() == EXTRAS_SHA
    with TemporaryDirectory(prefix="lamp-hooks-", dir=OUT) as temp:
        work = Path(temp)
        extras = work / "extras.jar"
        extras.write_bytes(extras_bytes)
        source = work / "LevelTicksPaidMixin.java"
        source.write_text(updated_source(), encoding="utf-8", newline="\n")
        cp = os.pathsep.join(path.as_posix() for path in [predecessor, mixin, extras, vanilla, *native])
        args = work / "javac.args"
        args.write_text(f'--release 21\n-proc:none\n-encoding UTF-8\n-d "{work.as_posix()}"\n'
                        f'-cp "{cp}"\n"{source.as_posix()}"\n', encoding="utf-8")
        subprocess.run([shutil.which("javac"), "@" + str(args)], check=True, timeout=60)
        return (work / CLASS).read_bytes()


def main():
    loaded = load_plan(PARENT)
    component = "paid-native-lamp"
    before = loaded["components"][component]
    after = deepcopy(before)
    row = next(item for item in after["compiled"] if item["mod_id"] == "atmxredstoneboundary")
    source = ROOT / row["path"]
    assert sha256(source) == row["sha256"]
    OUT.mkdir(exist_ok=True)
    with ZipFile(source) as archive:
        entries = {name: archive.read(name) for name in archive.namelist() if not name.endswith("/")}
    entries[CLASS] = compile_class(source)
    target = OUT / source.name
    with TemporaryDirectory(dir=OUT) as temp:
        draft = Path(temp) / target.name
        write_zip(draft, entries)
        if target.exists():
            assert sha256(target) == sha256(draft)
        else:
            draft.rename(target)
    row.update(path=target.relative_to(ROOT).as_posix(), sha256=sha256(target))
    plan = {"name": "ATM10 Expanded Integrated.219.4", "parent": loaded["parent"], "plans": [PARENT],
            "component_replacements": {component: {"previous_sha256": hash_bytes(encode_json(before)),
                                                   "definition": after}}}
    file = ROOT / "development/packaging/candidates" / (PLAN + ".json")
    raw = json.dumps(plan, indent=2) + "\n"
    if file.exists():
        assert file.read_text(encoding="utf-8") == raw
    else:
        with file.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(raw)


if __name__ == "__main__":
    main()
