#!/usr/bin/env python3
"""Clean temporary files in tmp/ and raw source files in bahan/ while preserving .gitkeep.

Usage:
  python3 scripts/cleanup.py             # hapus isi bahan/ dan tmp/
  python3 scripts/cleanup.py --only-tmp  # hapus isi tmp/ saja
  python3 scripts/cleanup.py --only-bahan
"""
import argparse
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def clean_dir(folder: Path) -> int:
    if not folder.exists():
        return 0
    removed = 0
    for item in folder.iterdir():
        if item.name == ".gitkeep":
            continue
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()
        removed += 1
    return removed


def cleanup_workspace(clean_bahan: bool = True, clean_tmp: bool = True) -> dict:
    res = {}
    if clean_tmp:
        res["tmp_removed"] = clean_dir(REPO_ROOT / "tmp")
    if clean_bahan:
        res["bahan_removed"] = clean_dir(REPO_ROOT / "bahan")
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Hapus isi folder bahan/ dan tmp/ setelah video selesai.")
    ap.add_argument("--only-tmp", action="store_true", help="Hanya bersihkan tmp/")
    ap.add_argument("--only-bahan", action="store_true", help="Hanya bersihkan bahan/")
    args = ap.parse_args()

    do_tmp = not args.only_bahan
    do_bahan = not args.only_tmp
    stats = cleanup_workspace(clean_bahan=do_bahan, clean_tmp=do_tmp)
    print("Cleanup selesai:", stats)
