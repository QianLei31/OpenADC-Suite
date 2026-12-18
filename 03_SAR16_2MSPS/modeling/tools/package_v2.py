"""Package sources and executed evidence; never invokes MATLAB."""
from pathlib import Path
import datetime
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BACKUP = ROOT / "versions" / "v1_source" / "MANIFEST.json"
if not BACKUP.exists():
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    BACKUP.write_bytes((ROOT / "MANIFEST.json").read_bytes())
previous = json.loads(BACKUP.read_text(encoding="utf-8-sig"))
files = {ROOT / item["path"] for item in previous["files"]}
for directory in ("matlab", "tests", "docs"):
    files.update(p for p in (ROOT / directory).rglob("*")
                 if p.is_file() and p.suffix in (".m", ".md", ".mexw64"))
files.update(ROOT / name for name in
             ("README.md", "AGENTS.md", "run_demo.m", "startup_sar16.m",
              "models/sar16_time_domain.slx", "tools/package_v2.py"))
v2 = ROOT / "results" / "v2"
for p in v2.rglob("*"):
    if not p.is_file():
        continue
    if p.parent == v2 and (p.name.startswith(("pilot_", "cached_"))
                          or p.stem == "target_900k"):
        continue
    if p.suffix in (".mat", ".json", ".png", ".pdf"):
        files.add(p)
files = sorted(p for p in files if p.is_file() and p.name != "MANIFEST.json")
entries = [{"path": p.relative_to(ROOT).as_posix(), "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]
manifest = {"created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "project": ROOT.name, "algorithm_version": 2,
            "execution": "Configured official MathWorks MATLAB MCP, R2022b",
            "files": entries}
manifest_path = ROOT / "MANIFEST.json"
manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
files.append(manifest_path)
output = Path.home() / "Desktop" / "SAR16_2MSPS_MATLAB_Simulink_v2_2026-10-19.zip"
prefix = ROOT.name + "_v2/"
with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=7) as archive:
    for p in files:
        archive.write(p, prefix + p.relative_to(ROOT).as_posix())
with zipfile.ZipFile(output) as archive:
    assert archive.testzip() is None
    for item in entries:
        content = archive.read(prefix + item["path"])
        assert len(content) == item["bytes"]
        assert hashlib.sha256(content).hexdigest() == item["sha256"]
info = {"archive": str(output), "files": len(files), "bytes": output.stat().st_size,
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "crc_and_manifest_verified": True}
(ROOT / "PACKAGE_INFO_v2.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
print(json.dumps(info, indent=2))
