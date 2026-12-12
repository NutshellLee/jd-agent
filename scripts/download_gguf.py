#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多线程分块下载（支持断点续传），用于大 GGUF 文件。

用法: python download_gguf.py URL OUT [--threads 16]
"""
import argparse, os, queue, sys, threading, time, urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
CHUNK = 32 * 1024 * 1024
PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
_OPENER = (urllib.request.build_opener(urllib.request.ProxyHandler({"https": PROXY, "http": PROXY}))
           if PROXY else urllib.request.build_opener())


def _open(req, timeout=60):
    return _OPENER.open(req, timeout=timeout)


def probe(url):
    """返回 (总字节数, 是否支持 Range)。ModelScope 的 HEAD 不带长度，需要 GET 探测。"""
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        with _open(req, timeout=30) as r:
            n = int(r.headers.get("Content-Length") or 0)
            if n:
                return n, True
    except Exception:
        pass
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Range": "bytes=0-0"})
    with _open(req, timeout=30) as r:
        cr = r.headers.get("Content-Range") or ""
        if "/" in cr:
            return int(cr.rsplit("/", 1)[1]), True
        n = int(r.headers.get("Content-Length") or 0)
        return n, False


def get_range(url, start, end):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Range": f"bytes={start}-{end}"})
    with _open(req, timeout=60) as r:
        return r.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("out")
    ap.add_argument("--threads", type=int, default=16)
    a = ap.parse_args()
    total, ranges = probe(a.url)
    if not total:
        raise SystemExit("no content length")
    print("size", round(total / 1e9, 2), "GB | ranges:", ranges, flush=True)
    if not ranges:
        print("server 不支持 Range，改单线程", flush=True)
        part = a.out + ".part"
        done = os.path.getsize(part) if os.path.exists(part) else 0
        req = urllib.request.Request(a.url, headers={"User-Agent": "Mozilla/5.0", "Range": f"bytes={done}-"})
        with _open(req, timeout=120) as r, open(part, "ab") as f:
            while True:
                b = r.read(4 * 1024 * 1024)
                if not b:
                    break
                f.write(b)
        os.replace(part, a.out)
        print("DONE single", flush=True)
        return
    part = a.out + ".part"
    done = os.path.getsize(part) if os.path.exists(part) else 0
    if done >= total:
        os.replace(part, a.out)
        print("already complete")
        return
    f = open(part, "r+b" if done else "wb")
    f.truncate(total)
    lock = threading.Lock()
    pos = {"done": done}
    t0 = time.time()
    chunks = list(range(done, total, CHUNK))
    q = queue.Queue()
    for c in chunks:
        q.put((c, min(c + CHUNK - 1, total - 1)))

    def worker():
        while True:
            try:
                start, end = q.get_nowait()
            except queue.Empty:
                return
            for attempt in range(3):
                try:
                    data = get_range(a.url, start, end)
                    with lock:
                        f.seek(start)
                        f.write(data)
                        pos["done"] += len(data)
                        el = time.time() - t0
                        print("progress %.1f%% %.2f MB/s" % (pos["done"] * 100 / total,
                              pos["done"] / 1e6 / max(el, 0.1)), flush=True)
                    break
                except Exception as e:
                    time.sleep(1 + attempt)
            else:
                print("chunk failed", start, flush=True)

    threads = [threading.Thread(target=worker) for _ in range(a.threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    f.close()
    if os.path.getsize(part) >= total:
        os.replace(part, a.out)
        print("DONE", round((time.time() - t0) / 60, 1), "min", flush=True)
    else:
        print("INCOMPLETE", flush=True)


if __name__ == "__main__":
    main()
