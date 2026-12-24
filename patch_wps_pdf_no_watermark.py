# -*- coding: utf-8 -*-
r"""
WPS Office 12.1.0.30321 - kufepdfcommon.dll 4-point patcher.

Changes the parsed <TrialFlag edit="..."> boolean to 0 so saved PDFs carry
TrialFlag edit="0" instead of "1". Visible trial watermark XObject removal is
handled by strip_wps_trial_watermark.py / watch_and_strip.py.

Usage:
  python -X utf8 patch_wps_pdf_no_watermark.py
  python -X utf8 patch_wps_pdf_no_watermark.py --dry-run
  python -X utf8 patch_wps_pdf_no_watermark.py --restore
"""
import argparse
import glob
import hashlib
import os
import re
import shutil
import sys
import time

EXPECTED_SHA256 = "2e7eb4a8ef558ce7244b697a5982fd1a8b0490771118ea6dfd22341610fe174e"
DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "wps-pdf-no-watermark")
DEFAULT_BACKUP_DIR = os.path.join(DATA_DIR, "backups")

# (file_offset, original_hex, patched_hex, description)
PATCHES = [
    (0x1E2521, "0f94c0", "31c090", "P1 force AL=0 before TrialFlag edit write (VA 0x101e3121)"),
    (0x1D8CE3, "0f85a6000000", "909090909090", "P2 NOP FindEditTrialWatermark e9 hit branch (VA 0x101d98e3)"),
    (0x1DAE03, "0f44ca", "8bca90", "P3 force TrialFlag edit=0 in XML serializer (VA 0x101dba03)"),
    (0x4D4153, "7414", "eb14", "P4 skip trial watermark draw branch (VA 0x104d4d53)"),
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def version_key(path):
    m = re.search(r"(\d+)\.(\d+)\.(\d+)\.(\d+)", path)
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0, 0)


def find_default_dll():
    roots = [
        r"C:\Program Files (x86)\WPS Office",
        r"C:\Program Files\WPS Office",
    ]
    cands = []
    for root in roots:
        cands.extend(glob.glob(os.path.join(root, "*", "office6", "kufepdfcommon.dll")))
    if not cands:
        return None
    return max(cands, key=version_key)


def latest_backup(backup_dir):
    if not os.path.isdir(backup_dir):
        return None
    names = [n for n in os.listdir(backup_dir) if n.startswith("kufepdfcommon.dll.bak-")]
    if not names:
        return None
    return os.path.join(backup_dir, max(names, key=lambda n: os.path.getmtime(os.path.join(backup_dir, n))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dll", default=None, help="path to kufepdfcommon.dll (auto-detected by default)")
    ap.add_argument("--sha256", default=EXPECTED_SHA256, help="expected original DLL SHA256")
    ap.add_argument("--backup-dir", default=DEFAULT_BACKUP_DIR)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--restore", action="store_true")
    args = ap.parse_args()

    dll = args.dll or find_default_dll()
    if not dll or not os.path.isfile(dll):
        print("kufepdfcommon.dll not found. Pass --dll <path>.")
        return 2
    if not os.access(dll, os.W_OK):
        print("DLL not writable; run from an elevated shell: " + dll)
        return 2

    os.makedirs(args.backup_dir, exist_ok=True)

    if args.restore:
        bak = latest_backup(args.backup_dir)
        if not bak:
            print("No backup found in " + args.backup_dir)
            return 2
        print("Restoring from " + bak)
        if not args.dry_run:
            shutil.copy2(bak, dll)
        print("Restored SHA256: " + sha256(dll))
        return 0

    cur = sha256(dll)
    print("DLL:", dll)
    print("SHA256:", cur)
    if args.sha256 and cur.lower() != args.sha256.lower():
        print("SHA256 differs from expected " + args.sha256)
        print("Abort. Pass --sha256 <hash> only for a reviewed matching build.")
        return 3

    with open(dll, "rb") as f:
        data = bytearray(f.read())
    for off, old_hex, new_hex, desc in PATCHES:
        old = bytes.fromhex(old_hex)
        new = bytes.fromhex(new_hex)
        assert len(old) == len(new)
        actual = bytes(data[off:off + len(old)])
        if actual != old:
            print("UNEXPECTED BYTES at 0x%x: got %s, expected %s (%s)" % (
                off, actual.hex(), old.hex(), desc))
            return 4
        print("OK 0x%06x: %s -> %s  %s" % (off, old.hex(), new.hex(), desc))
        if not args.dry_run:
            data[off:off + len(new)] = new

    if args.dry_run:
        print("Dry run complete; no changes written.")
        return 0

    bak = os.path.join(args.backup_dir, "kufepdfcommon.dll.bak-" + time.strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(dll, bak)
    print("Backup:", bak)
    tmp = dll + ".dsh-patch-tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dll)
    print("Patched SHA256:", sha256(dll))
    print("Close all WPS processes and reopen WPS PDF before use.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
