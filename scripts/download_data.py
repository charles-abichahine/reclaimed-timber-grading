"""Download Huber et al. 2026 from Zenodo into data/huber2026/ (git ignores it).

Run:  python -I -X utf8 scripts/download_data.py            (summary CSV + CT profiles, ~76 MB)
      python -I -X utf8 scripts/download_data.py --fields   (+ CT density/stiffness fields, 1.8 GB)

Dataset: Huber et al. (2025), Multimodal Reclaimed Timber Dataset, https://doi.org/10.5281/zenodo.17682667 (CC BY 4.0)
Paper:   Huber et al. (2026), Eur J Wood Wood Prod 84:81, https://doi.org/10.1007/s00107-026-02433-1

Every file is checked against Zenodo's md5. Files already in place are skipped.
"""
import argparse
import hashlib
import json
import shutil
import tarfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                    # repo root
DATA = ROOT / "data" / "huber2026"
RECORD = "https://zenodo.org/api/records/17682667"

# Zenodo file -> where it ends up (a file, or the folder an archive unpacks to)
FILES = {
    "result_summary.csv": DATA / "result_summary.csv",
    "README.md": DATA / "README_zenodo.md",
    "profiles.tar.gz": DATA / "profiles",
}
FIELDS = {"CM-models.tar.gz": DATA / "CM-models"}


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(url, path, checksum):
    """Download to path (skipped if the file is there with the right md5)."""
    if path.exists() and md5(path) == checksum:
        print(f"  ok      {path.name}")
        return
    print(f"  get     {path.name} ...")
    path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url) as r, open(path, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    if md5(path) != checksum:
        path.unlink()
        raise RuntimeError(f"md5 mismatch for {path.name}, file removed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fields", action="store_true", help="also get CM-models.tar.gz (1.8 GB)")
    args = ap.parse_args()

    with urllib.request.urlopen(RECORD) as r:
        files = {f["key"]: f for f in json.load(r)["files"]}
    wanted = {**FILES, **(FIELDS if args.fields else {})}

    for key, target in wanted.items():
        f = files[key]
        checksum = f["checksum"].split(":", 1)[1]
        if key.endswith(".tar.gz"):
            if target.is_dir() and any(target.iterdir()):
                print(f"  ok      {target.name}/ (already unpacked)")
                continue
            archive = DATA / "raw" / key
            fetch(f["links"]["self"], archive, checksum)
            print(f"  unpack  {key} -> {target.name}/")
            with tarfile.open(archive) as t:
                t.extractall(DATA, filter="data")      # refuses absolute paths and '..'
        else:
            fetch(f["links"]["self"], target, checksum)
    print("done:", DATA)


if __name__ == "__main__":
    main()
