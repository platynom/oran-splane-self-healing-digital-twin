import csv
import hashlib
import os
import shutil
import zipfile

ROOT = r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin"
SRC_ZIP = r"C:\Users\Admin\Downloads\ORAN.zip"
OUT = os.path.join(ROOT, "08_HARDWARE_LAB_2026-11-16")
RAW = os.path.join(OUT, "raw")
RESULTS = os.path.join(OUT, "results")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    # 2.1 Copy ZIP to OUT\raw\ORAN.zip
    dst_zip = os.path.join(RAW, "ORAN.zip")
    shutil.copy2(SRC_ZIP, dst_zip)

    src_size = os.path.getsize(SRC_ZIP)
    dst_size = os.path.getsize(dst_zip)
    src_hash = sha256_file(SRC_ZIP)
    dst_hash = sha256_file(dst_zip)
    assert src_size == dst_size, f"Size mismatch: {src_size} vs {dst_size}"
    assert src_hash == dst_hash, f"Hash mismatch: {src_hash} vs {dst_hash}"

    # 2.2 Extract OUT\raw\ORAN.zip into OUT\raw\
    with zipfile.ZipFile(dst_zip, "r") as z:
        z.extractall(RAW)

    oran_dir = os.path.join(RAW, "ORAN")
    oran_entries = sorted(os.listdir(oran_dir))
    print("Extracted ORAN entries:", len(oran_entries), oran_entries)

    # 2.3 Extract inner zips
    inner_map = {
        "capture_logs.zip": os.path.join(RAW, "capture"),
        "gm_logs.zip": os.path.join(RAW, "gm"),
        "slave_logs.zip": os.path.join(RAW, "slave"),
    }
    for zname, target_dir in inner_map.items():
        os.makedirs(target_dir, exist_ok=True)
        with zipfile.ZipFile(os.path.join(oran_dir, zname), "r") as iz:
            iz.extractall(target_dir)

    # 2.4 Verify run archives against expected hashes and .sha256 files
    expected_archives = [
        (
            "gm",
            os.path.join(RAW, "gm", "oran_lab", "run_administrator-HP-Z1-G9-Tower-Desktop-PC_20261116_1653.tar.gz"),
            os.path.join(RAW, "gm", "oran_lab", "run_administrator-HP-Z1-G9-Tower-Desktop-PC_20261116_1653.tar.gz.sha256"),
            "0984c4a772876037d2202a1673fcd86442649fe1680612f023564663f9f695e4",
        ),
        (
            "slave",
            os.path.join(RAW, "slave", "oran_lab", "run_glab-System-Product-Name_20261116_1658.tar.gz"),
            os.path.join(RAW, "slave", "oran_lab", "run_glab-System-Product-Name_20261116_1658.tar.gz.sha256"),
            "b187d627b9c41f0dff7a346e7d0e50bf326c68c66f7ffb394d5b4ab53fb4345b",
        ),
        (
            "capture",
            os.path.join(RAW, "capture", "oran_lab", "run_lab5g-NUC12DCMi9_20261116_1656.tar.gz"),
            os.path.join(RAW, "capture", "oran_lab", "run_lab5g-NUC12DCMi9_20261116_1656.tar.gz.sha256"),
            "def4ea90f152fb555ebb1471dd03fad8d2502b94ecc73d3240b49ba3027c70c0",
        ),
    ]

    lines = [
        "# SHA-256 Verification Log (Part 2)",
        f"ORAN.zip (original: {SRC_ZIP}) size={src_size} sha256={src_hash}",
        f"ORAN.zip (copy:     {dst_zip}) size={dst_size} sha256={dst_hash}",
        f"ORAN.zip copy match: {'MATCH' if src_hash == dst_hash else 'MISMATCH'}",
        "",
        "# Run Archive SHA-256 Checks",
    ]
    all_arch_ok = True
    for role, tgz_path, sha_path, expected in expected_archives:
        actual = sha256_file(tgz_path)
        sha_file_hash = open(sha_path, "r", encoding="utf-8").read().strip().split()[0].lower()
        ok = (actual == expected == sha_file_hash)
        if not ok:
            all_arch_ok = False
        lines.append(
            f"[{role}] {os.path.basename(tgz_path)}: actual={actual} expected={expected} "
            f"sha256_file={sha_file_hash} status={'MATCH' if ok else 'MISMATCH'}"
        )
        print(role, "MATCH" if ok else "MISMATCH", actual)

    with open(os.path.join(RESULTS, "hashes.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    # 2.5 Write OUT\results\file_inventory.csv
    inv_rows = []
    for dirpath, _, filenames in os.walk(RAW):
        for fn in sorted(filenames):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, RAW).replace("\\", "/")
            parts = rel.split("/")
            # Determine machine and folder name
            if parts[0] == "ORAN.zip":
                machine = "root_archive"
                folder_name = "."
            elif parts[0] == "ORAN":
                machine = "shared_kit"
                folder_name = "ORAN"
            elif parts[0] == "capture":
                machine = "capture (lab5g-NUC12DCMi9)"
                folder_name = parts[2] if len(parts) >= 4 else (parts[1] if len(parts) >= 2 else ".")
            elif parts[0] == "gm":
                machine = "gm (administrator-HP-Z1-G9-Tower-Desktop-PC)"
                folder_name = parts[2] if len(parts) >= 4 else (parts[1] if len(parts) >= 2 else ".")
            elif parts[0] == "slave":
                machine = "slave (glab-System-Product-Name)"
                folder_name = parts[2] if len(parts) >= 4 else (parts[1] if len(parts) >= 2 else ".")
            else:
                machine = "unknown"
                folder_name = parts[0]

            inv_rows.append({
                "path": rel,
                "size": os.path.getsize(full),
                "sha256": sha256_file(full),
                "machine": machine,
                "folder_name": folder_name,
            })

    inv_rows.sort(key=lambda r: r["path"])
    inv_csv = os.path.join(RESULTS, "file_inventory.csv")
    with open(inv_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["path", "size", "sha256", "machine", "folder_name"])
        w.writeheader()
        w.writerows(inv_rows)

    print(f"Wrote {len(inv_rows)} rows to {inv_csv}; archive check all_ok={all_arch_ok}")


if __name__ == "__main__":
    main()
