import json, time, urllib.request, urllib.error
BASE = "http://127.0.0.1:8013"
for i in range(120):
    try:
        with urllib.request.urlopen(BASE + "/health", timeout=3) as r:
            j = json.loads(r.read())
        if j.get("ready"): print("health:", j); break
    except Exception: pass
    time.sleep(1)
def call(path, key=None, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    if key: req.add_header("X-API-Key", key)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:80]
print("no key    ->", call("/ask", body={"question": "有哪些要求博士的岗位"}))
print("bad key   ->", call("/ask", "wrong", {"question": "有哪些要求博士的岗位"}))
print("good key  ->", call("/ask", "test123", {"question": "有哪些要求博士的岗位"}))
print("metrics ok->", call("/metrics", "test123")[0])
print("metrics ko->", call("/metrics")[0])
