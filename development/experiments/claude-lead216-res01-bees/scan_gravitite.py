"""Detached census: every data/script member in the locked server JARs and the 215 server package that names Aether gravitite items."""
import io, json, re, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
PAT = re.compile(rb"aether:(?:enchanted_gravitite|gravitite_ore)|c:(?:ores|gems|ingots|raw_materials|storage_blocks)/gravitite|aether:processed/gravitite|gravitite_ore")
TEXT = (".json", ".js", ".zs", ".toml", ".snbt", ".mcfunction", ".txt")
hits = {}
def scan(zf, label, depth=0):
    for n in zf.namelist():
        low = n.lower()
        if low.endswith(".jar") and depth < 2 and "jarjar" in low:
            try: scan(zipfile.ZipFile(io.BytesIO(zf.read(n))), label + "!" + n, depth + 1)
            except Exception: pass
        elif low.endswith(TEXT) and "/advancement/" not in low and "/lang/" not in low:
            raw = zf.read(n)
            if PAT.search(raw): hits.setdefault(label, []).append(n)
for j in sorted((ROOT / "downloads/ServerFiles-8.6/mods").glob("*.jar")):
    try: scan(zipfile.ZipFile(j), j.name)
    except Exception as e: print("skip", j.name, e, file=sys.stderr)
pkg = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.215/ATM10-Expanded-Server.zip"
scan(zipfile.ZipFile(pkg), "package215")
up = ROOT / "downloads/ServerFiles-8.6"
for sub in ("kubejs", "config", "defaultconfigs", "world/datapacks"):
    for p in (up / sub).rglob("*") if (up / sub).exists() else []:
        if p.is_file() and p.suffix.lower() in TEXT and PAT.search(p.read_bytes()): hits.setdefault("upstream", []).append(str(p.relative_to(up)))
out = ROOT / "testing/claude-lead216-res01-bees/gravitite-census.json"
out.write_text(json.dumps(hits, indent=1, sort_keys=True))
for k, v in hits.items(): print(k, len(v)); [print("   ", x) for x in v[:40]]
