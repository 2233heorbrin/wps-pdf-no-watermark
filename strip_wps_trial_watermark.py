# -*- coding: utf-8 -*-
"""
Remove WPS PDF trial watermark + TrialFlag metadata from an already-saved PDF.

Usage:
  python3 strip_wps_trial_watermark.py INPUT.pdf OUTPUT.pdf
"""
import argparse
import re
import sys
import zlib
from pypdf import PdfReader, PdfWriter

ARTIFACT_RE = re.compile(
    rb"/Artifact\s*<<[^>]*?/Subtype\s*/Watermark[^>]*?>>\s*BDC.*?EMC",
    re.S,
)
BT_RE = re.compile(rb"BT\b.*?\bET", re.S)
XOBJ_RE = re.compile(rb"q\s+684 0 0 140 0 0 cm\s+/KSPX1 Do\s+Q")
LITERAL_RE = re.compile(rb"\(((?:\\.|[^\\()])*)\)")


def decode_block_text(block: bytes) -> str:
    out = []
    for m in LITERAL_RE.finditer(block):
        s = m.group(1)
        s = re.sub(rb"\\([nrtbf()\\])", lambda x: {
            b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"
        }.get(x.group(1), x.group(1)), s)
        out.append(s.decode("latin1", "replace"))
    return "".join(out)


def clean_stream(data: bytes) -> bytes:
    before = len(data)
    data = ARTIFACT_RE.sub(b"", data)
    data = XOBJ_RE.sub(b"", data)

    def bt_repl(m):
        t = decode_block_text(m.group(0))
        low = t.lower()
        if ("wps pdf" in low or "trial version" in low or "wps pdf" in low.replace(" ", "")):
            return b""
        return m.group(0)

    data = BT_RE.sub(bt_repl, data)
    return data, before - len(data)


def is_wps_trial_pdf(path: str) -> bool:
    raw = open(path, "rb").read()
    markers = (b"WatermarkSettings", b"TrialFlag", b"WPS PDF",
               b"KSPX1", b"/Subtype/Watermark")
    if any(m in raw for m in markers):
        return True
    for m in re.finditer(rb"stream\r?\n", raw):
        s = m.end()
        e = raw.find(b"endstream", s)
        if e < 0:
            continue
        try:
            dec = zlib.decompress(raw[s:e].strip(b"\r\n"))
        except Exception:
            dec = raw[s:e]
        if any(marker in dec for marker in markers):
            return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--force", action="store_true", help="strip even without WPS trial markers")
    args = ap.parse_args()
    src, dst = args.input, args.output
    if not args.force and not is_wps_trial_pdf(src):
        print("SKIP: not a WPS trial PDF:", src)
        return 1
    reader = PdfReader(src)
    writer = PdfWriter()
    writer.append(reader)

    catalog = writer._root_object
    if "/PieceInfo" in catalog:
        del catalog["/PieceInfo"]
    if "/Metadata" in catalog:
        meta = catalog["/Metadata"].get_object()
        try:
            raw = meta.get_data()
            if b"WatermarkSettings" in raw or b"TrialFlag" in raw:
                del catalog["/Metadata"]
        except Exception:
            del catalog["/Metadata"]

    removed = 0
    for page in writer.pages:
        res = page.get("/Resources")
        if res is not None:
            res = res.get_object()
            for kind, keys in (("/XObject", ("/KSPX1",)), ("/ExtGState", ("/KSPE2",))):
                if kind in res:
                    d = res[kind].get_object()
                    for k in keys:
                        if k in d:
                            del d[k]
        contents = page.get("/Contents")
        if contents is None:
            continue
        items = contents if isinstance(contents, list) else [contents]
        for ref in items:
            obj = ref.get_object()
            if not hasattr(obj, "get_data"):
                continue
            try:
                data = obj.get_data()
            except Exception:
                continue
            new_data, delta = clean_stream(data)
            if delta:
                obj.set_data(new_data)
                removed += delta

    # Remove WPS trial metadata streams and PieceInfo wherever attached.
    for obj in writer._objects:
        try:
            o = obj.get_object()
        except Exception:
            continue
        if hasattr(o, "get_data"):
            try:
                sd = o.get_data()
                if b"WatermarkSettings" in sd or b"TrialFlag" in sd:
                    o.set_data(b"")
                else:
                    nd, delta = clean_stream(sd)
                    if delta:
                        o.set_data(nd)
                        removed += delta
            except Exception:
                pass
        if hasattr(o, "keys"):
            for key in ("/PieceInfo", "/Metadata"):
                if key in o:
                    del o[key]
            if "/Resources" in o:
                res = o["/Resources"].get_object()
                for kind, keys in (("/XObject", ("/KSPX1",)), ("/ExtGState", ("/KSPE2",))):
                    if kind in res:
                        dd = res[kind].get_object()
                        for k in keys:
                            if k in dd:
                                del dd[k]

    with open(dst, "wb") as f:
        writer.write(f)

    raw = open(dst, "rb").read()
    print("Wrote", dst)
    print("Bytes removed from content streams:", removed)
    print("WatermarkSettings present:", b"WatermarkSettings" in raw)
    print("TrialFlag present:", b"TrialFlag" in raw)

    try:
        import fitz
        doc = fitz.open(dst)
        txt = "\n".join(p.get_text() for p in doc)
        print("Text contains WPS PDF:", "WPS PDF" in txt)
        print("Text contains trial version:", "trial version" in txt.lower())
        print("Extracted text head:", txt[:300].replace("\n", " | "))
    except Exception as e:
        print("fitz check skipped:", e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
