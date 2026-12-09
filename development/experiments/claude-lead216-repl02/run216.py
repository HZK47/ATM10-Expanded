import sys, json, pickle
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "claude-wave-replication"))
import conservation_audit as ca
OUT = HERE.parents[2] / "testing/claude-lead216-repl02"
V = "0.1.0-dev.integrated.216"
profile = ca.open_profile(V)
sources, missing = ca.provider_sources(profile)
loaded = ca.mod_ids(sources)
work = OUT / "work"; work.mkdir(exist_ok=True)
observed = ca.capture_prices(profile, loaded, work)
prices, problems = ca.price_table(observed, profile.server.read("overlay/config/replication/replication.toml"))
scan = ca.scan_profile(profile, sources)
tags = ca.Tags(scan.tags)
# Selected KubeJS script removes this exact generator recipe (iron-furnaces-prismarine-fuel-hold); the audit does not model scripts.
HOLD = "ironfurnaces:generator_blasting/prismarine"
print("hold id present:", HOLD in scan.recipes)
scan.recipes.pop(HOLD, None)
conv, touched = ca.paid_conversions(scan, tags, prices, loaded)
findings = ca.evaluate(prices, scan, tags, conv, loaded)
(OUT / "findings_held.json").write_text(json.dumps({"problems": problems, "findings": findings, "prices": {k: v["matter"] for k, v in prices.items()}}, indent=1, default=str))
(OUT / "scan_held.pkl").write_bytes(pickle.dumps((dict(scan.recipes), {k: set(v) for k, v in scan.tags.items()}, loaded, dict(scan.fuels), {k: v["matter"] for k, v in prices.items()})))
print(len(prices), problems, list(findings))
