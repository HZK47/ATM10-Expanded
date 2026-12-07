"""Generate an exact local HNN 6.5.1 mimic overlay from the verified original JAR."""
import hashlib
import json
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

BASELINE_SHA256 = "dd56c109a76cdd2c2bf73a1e62aed7218d087fa1401a539b0d5576386f9ff545"
MIMIC_RESOURCE = "data/hostilenetworks/data_models/artifacts/mimic.json"
PACK_NAME = "atmx_hnn_mimic_rewards"


def mimic_overlay(original: Path):
    return mimic_overlay_from_jar(original.read_bytes())


def mimic_overlay_from_jar(data):
    if hashlib.sha256(data).hexdigest() != BASELINE_SHA256:
        raise ValueError("The mimic overlay requires the exact baseline HNN 6.5.1 JAR")
    with ZipFile(BytesIO(data)) as archive:
        model = archive.read(MIMIC_RESOURCE)
    metadata = {"pack": {"pack_format": 48, "description": "ATM10 Expanded HNN 6.5.1 mimic reward table"}}
    return {
        "pack.mcmeta": (json.dumps(metadata, indent=2) + "\n").encode("utf-8"),
        MIMIC_RESOURCE: model,
    }