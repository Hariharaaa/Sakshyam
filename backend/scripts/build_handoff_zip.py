"""Build the shareable project zip (no secrets, no machine-specific installs). Run from the project root:

    backend\\.venv\\Scripts\\python backend\\scripts\\build_handoff_zip.py

Excludes .env files, local databases, exports, installed packages, caches, teammates' raw drops and old zips.
Shell scripts are written with LF line endings and executable permissions so they run on macOS / Linux.
"""
from __future__ import annotations

import fnmatch
import os
import stat
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Sakshyam_GoodFellas_Datanyx26.zip"
PREFIX = "sakshyam"  # top folder inside the zip

INCLUDE_TOP = ["backend", "frontend", "trust", "analytics", "docs", "README.md", "HANDOFF_FOR_TEAMMATE.md",
               "setup.sh", "start-demo.sh", "start-demo.ps1", ".gitignore"]
SKIP_DIRS = {"node_modules", ".venv", ".next", "__pycache__", ".pytest_cache", ".cache", ".git", ".turbo"}
SKIP_PATHS = {"backend/data/outbox"}  # exports contain headlines
SKIP_FILES = [".env", ".env.local", "*.db", "*.db-journal", "*.zip", ".DS_Store", "*.pyc", "*.partial",
              "tsconfig.tsbuildinfo", "frontend/public/maplibre-gl-worker.mjs", "next-env.d.ts.bak"]
EXEC = {"setup.sh", "start-demo.sh"}


def skipped(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    if any(rel == p or rel.startswith(p + "/") for p in SKIP_PATHS):
        return True
    return any(fnmatch.fnmatch(name, pat) or fnmatch.fnmatch(rel, pat) for pat in SKIP_FILES)


def main() -> int:
    files: list[Path] = []
    for top in INCLUDE_TOP:
        p = ROOT / top
        if p.is_file():
            files.append(p)
            continue
        for dirpath, dirnames, filenames in os.walk(p):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS
                           and not any((Path(dirpath, d).relative_to(ROOT).as_posix()) == s for s in SKIP_PATHS)]
            files += [Path(dirpath, f) for f in filenames]
    kept = [f for f in files if not skipped(f.relative_to(ROOT).as_posix())]
    OUT.unlink(missing_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(kept):
            rel = f.relative_to(ROOT).as_posix()
            data = f.read_bytes()
            info = zipfile.ZipInfo(f"{PREFIX}/{rel}", date_time=(2026, 11, 29, 9, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o644
            if rel in EXEC or rel.endswith(".sh"):
                data = data.replace(b"\r\n", b"\n")  # macOS / Linux line endings
                mode = 0o755
            info.external_attr = (stat.S_IFREG | mode) << 16
            info.create_system = 3  # unix, so permissions are honoured by unzip
            z.writestr(info, data)
    size = OUT.stat().st_size / 1e6
    print(f"{OUT.name}: {len(kept)} files, {size:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
