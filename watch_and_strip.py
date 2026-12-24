# -*- coding: utf-8 -*-
r"""
Watch folders for WPS PDF trial-watermark output and strip it in place.

No watermarked backup is kept. Logs and single-instance lock live under
%LOCALAPPDATA%\wps-pdf-no-watermark (outside the program directory).

Usage:
  python -X utf8 watch_and_strip.py [DIR1] [DIR2] ...
Default dirs: Desktop, Documents
"""
import os
import subprocess
import sys
import time

PY = sys.executable
HERE = os.path.dirname(os.path.abspath(__file__))
STRIPPER = os.path.join(HERE, "strip_wps_trial_watermark.py")
DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "wps-pdf-no-watermark")
LOG = os.path.join(DATA_DIR, "watcher.log")
LOCK = os.path.join(DATA_DIR, "watcher.lock")
POLL = 1.0
TMP_PREFIX = ".dsh_wps_clean_"
OLD_CLEAN_SUFFIX = ".dsh_clean.pdf"
OLD_BACKUP_SUFFIX = ".wps_trial_raw.pdf"


def log(msg):
    line = time.strftime("%Y-%m-%d %H:%M:%S") + " " + msg
    print(line, flush=True)
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def file_stat(p):
    try:
        st = os.stat(p)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def wait_stable(p, timeout=12.0):
    prev = file_stat(p)
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(0.4)
        cur = file_stat(p)
        if cur is None:
            return None
        if cur == prev:
            return cur
        prev = cur
    return None


def is_wps_trial(p):
    probe = p + ".dsh_probe.tmp"
    r = subprocess.run([PY, "-X", "utf8", STRIPPER, p, probe],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if os.path.exists(probe):
        os.remove(probe)
    return r.returncode == 0


def replace_with_retry(src, dst, tries=20, delay=0.5):
    for _ in range(tries):
        try:
            os.replace(src, dst)
            return True
        except OSError:
            time.sleep(delay)
    return False


def remove_old_backup(p):
    bak = p + OLD_BACKUP_SUFFIX
    if os.path.exists(bak):
        try:
            os.remove(bak)
            log("DELETED watermarked backup " + bak)
        except OSError as e:
            log("DELETE_BACKUP_FAILED " + bak + " " + str(e))


def process(p):
    st = wait_stable(p)
    if not st:
        return False
    tmp = os.path.join(os.path.dirname(p),
                       TMP_PREFIX + str(os.getpid()) + "_" + str(int(time.time() * 1000)) + ".tmp")
    try:
        r = subprocess.run([PY, "-X", "utf8", STRIPPER, p, tmp],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0 or not os.path.isfile(tmp):
            if os.path.exists(tmp):
                os.remove(tmp)
            return False
        if not replace_with_retry(tmp, p):
            log("REPLACE_PENDING " + p + " (tmp kept: " + tmp + ")")
            return False
        remove_old_backup(p)
        log("CLEANED " + p + " -> in-place no-watermark PDF")
        return True
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def cleanup_leftovers(dirs):
    for d in dirs:
        try:
            fns = list(os.listdir(d))
        except OSError:
            continue
        for fn in fns:
            p = os.path.join(d, fn)
            if fn.endswith(OLD_BACKUP_SUFFIX):
                try:
                    os.remove(p)
                    log("DELETED old watermarked backup " + p)
                except OSError as e:
                    log("DELETE_FAILED " + p + " " + str(e))
            elif fn.endswith(OLD_CLEAN_SUFFIX):
                orig = p[:-len(OLD_CLEAN_SUFFIX)]
                if os.path.exists(orig) and is_wps_trial(orig):
                    if replace_with_retry(p, orig):
                        log("RECOVERED leftover clean file -> " + orig)
                        remove_old_backup(orig)
                    else:
                        log("RECOVER_PENDING " + orig)
                else:
                    try:
                        os.remove(p)
                        log("DELETED leftover clean file " + p)
                    except OSError:
                        pass
            elif fn.startswith(TMP_PREFIX) and fn.endswith(".tmp"):
                try:
                    if time.time() - os.path.getmtime(p) > 1800:
                        os.remove(p)
                        log("DELETED stale tmp " + p)
                except OSError:
                    pass


def acquire_single_instance():
    try:
        import psutil
        if os.path.isfile(LOCK):
            pid = int(open(LOCK, encoding="utf-8").read().strip())
            if psutil.pid_exists(pid):
                proc = psutil.Process(pid)
                if "watch_and_strip.py" in " ".join(proc.cmdline()):
                    return False
    except Exception:
        pass
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(LOCK, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))
    return True


def main():
    if not acquire_single_instance():
        log("ALREADY_RUNNING; exiting")
        return
    dirs = sys.argv[1:] or [
        os.path.join(os.path.expanduser("~"), "Desktop"),
        os.path.join(os.path.expanduser("~"), "Documents"),
    ]
    dirs = [d for d in dirs if os.path.isdir(d)]
    log("START (no watermarked backup): " + ", ".join(dirs))
    cleanup_leftovers(dirs)
    seen = {}
    for d in dirs:
        for fn in os.listdir(d):
            if fn.lower().endswith(".pdf") and not fn.endswith((OLD_BACKUP_SUFFIX, OLD_CLEAN_SUFFIX)):
                p = os.path.join(d, fn)
                seen[p] = file_stat(p)
    while True:
        for d in dirs:
            try:
                fns = os.listdir(d)
            except OSError:
                continue
            for fn in fns:
                if not fn.lower().endswith(".pdf"):
                    continue
                if fn.endswith((OLD_BACKUP_SUFFIX, OLD_CLEAN_SUFFIX)):
                    if fn.endswith(OLD_BACKUP_SUFFIX):
                        remove_old_backup(os.path.join(d, fn))
                    continue
                p = os.path.join(d, fn)
                st = file_stat(p)
                if st is None:
                    continue
                if p not in seen:
                    seen[p] = st
                    log("NEW " + p)
                    process(p)
                    seen[p] = file_stat(p)
                elif seen[p] != st:
                    seen[p] = st
                    log("MOD " + p)
                    process(p)
                    seen[p] = file_stat(p)
        time.sleep(POLL)


if __name__ == "__main__":
    main()
