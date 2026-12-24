# -*- coding: utf-8 -*-
r"""Self-check for wps-pdf-no-watermark.

Usage:
  python -X utf8 selftest.py
  python -X utf8 selftest.py --dll "C:\Program Files (x86)\WPS Office\...\kufepdfcommon.dll"
"""
import argparse
import hashlib
import importlib.util
import os
import py_compile
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MODULES = ["patch_wps_pdf_no_watermark", "strip_wps_trial_watermark", "watch_and_strip"]
EXPECTED_SHA256 = "2e7eb4a8ef558ce7244b697a5982fd1a8b0490771118ea6dfd22341610fe174e"


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dll", default=None, help="optional: verify original patch bytes in a DLL")
    args = ap.parse_args()

    ok = True
    for name in MODULES:
        path = os.path.join(HERE, name + ".py")
        py_compile.compile(path, doraise=True)
        print("PASS compile", name)

    for dep in ("pypdf", "fitz", "psutil"):
        try:
            __import__(dep)
            print("PASS import", dep)
        except ImportError as e:
            print("FAIL import", dep, e)
            ok = False

    patcher = load("patch_wps_pdf_no_watermark")
    stripper = load("strip_wps_trial_watermark")
    assert len(patcher.PATCHES) == 4
    for off, old_hex, new_hex, desc in patcher.PATCHES:
        assert len(bytes.fromhex(old_hex)) == len(bytes.fromhex(new_hex))
    print("PASS patch table 4 points")

    assert hasattr(stripper, "ARTIFACT_RE") and hasattr(stripper, "is_wps_trial_pdf")
    print("PASS stripper markers")

    if args.dll:
        cur = hashlib.sha256(open(args.dll, "rb").read()).hexdigest()
        if cur.lower() != EXPECTED_SHA256.lower():
            print("FAIL dll sha256", cur)
            ok = False
        else:
            data = open(args.dll, "rb").read()
            for off, old_hex, _, _ in patcher.PATCHES:
                got = data[off:off + len(bytes.fromhex(old_hex))].hex()
                if got != old_hex:
                    print("FAIL patch bytes at 0x%x: %s" % (off, got))
                    ok = False
            print("PASS original DLL bytes match patch table")

    print("ALL PASS" if ok else "SELFTEST FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
