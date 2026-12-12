#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HTTP 服务层：把现有 Agent 包成可部署接口。不改检索/Agent 主路径。

启动：python -m uvicorn server:app --host 0.0.0.0 --port 8000 --app-dir scripts
接口：
  GET  /health   就绪状态（不需要 key）
  POST /ask      {"question": "...", "resume": "", "history": []}   需要 X-API-Key
  GET  /metrics  请求数、缓存命中、分位时延                          需要 X-API-Key
安全：
  - 权限：设置 JD_ACCESS_KEY 后，/ask 与 /metrics 校验 X-API-Key；未设置时为开发模式放行
  - 审计：每次请求写一行 JSONL 到 reports/audit.jsonl（问题已脱敏、只留前 80 字）
  - 脱敏：响应与审计里的手机号、邮箱、身份证号、长数字串打码
"""
import os, sys, time, json, hashlib, threading, statistics, re, subprocess
from collections import deque, OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

MAX_CACHE = int(os.environ.get("JD_CACHE_MAX", "512"))
CACHE_TTL = int(os.environ.get("JD_CACHE_TTL", "3600"))
CONCURRENCY = int(os.environ.get("JD_AGENT_CONCURRENCY", "8"))
FAIL_MODE = os.environ.get("JD_AGENT_FAIL", "0") == "1"
ACCESS_KEY = (os.environ.get("JD_ACCESS_KEY") or "").strip()
AUDIT_PATH = os.environ.get("JD_AUDIT_LOG") or os.path.join(os.path.dirname(HERE), "reports", "audit.jsonl")

app = FastAPI(title="jd-agent", version="1.1")

_sem = threading.BoundedSemaphore(CONCURRENCY)
_cache = OrderedDict()
_cache_lock = threading.Lock()
_audit_lock = threading.Lock()
_run_agent = {}
_ready = {"value": False}
_t0 = time.time()

_stats = {"requests": 0, "cache_hits": 0, "errors": 0, "degraded": 0, "auth_denied": 0}
_lat = deque(maxlen=2000)
_lat_lock = threading.Lock()

PHONE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IDCARD = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
BANK = re.compile(r"(?<!\d)\d{16,19}(?!\d)")


def mask(text):
    """手机号/邮箱/身份证/长数字串打码"""
    if not text:
        return text
    t = str(text)
    t = PHONE.sub(lambda m: m.group(0)[:3] + "****" + m.group(0)[-4:], t)
    t = EMAIL.sub(lambda m: m.group(0)[0] + "***@" + m.group(0).split("@")[-1], t)
    t = IDCARD.sub("**************** ", t)
    t = BANK.sub("**** ", t)
    return t


def _audit(rec):
    """审计：失败不影响请求"""
    try:
        os.makedirs(os.path.dirname(AUDIT_PATH), exist_ok=True)
        with _audit_lock:
            with open(AUDIT_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _auth_ok(request):
    if not ACCESS_KEY:
        return True
    return (request.headers.get("x-api-key") or "").strip() == ACCESS_KEY


def _load():
    import agent
    _run_agent["f"] = agent.run_agent
    try:
        from stat_router import try_answer
        _run_agent["router"] = try_answer
    except Exception:
        _run_agent["router"] = None
    _ready["value"] = True


def _warm():
    try:
        _load()
        if _run_agent.get("router"):
            _run_agent["router"]("有哪些要求博士的岗位")
    except Exception as e:
        print("[warm] failed:", e, flush=True)


@app.on_event("startup")
def _startup():
    threading.Thread(target=_warm, daemon=True).start()


def _cache_key(q, resume, history):
    h = json.dumps([q, resume or "", history or []], ensure_ascii=False, sort_keys=True)
    return hashlib.md5(h.encode("utf-8")).hexdigest()


def _cache_get(k):
    with _cache_lock:
        v = _cache.get(k)
        if not v:
            return None
        ts, val = v
        if time.time() - ts > CACHE_TTL:
            _cache.pop(k, None)
            return None
        _cache.move_to_end(k)
        return val


def _cache_put(k, val):
    with _cache_lock:
        _cache[k] = (time.time(), val)
        _cache.move_to_end(k)
        while len(_cache) > MAX_CACHE:
            _cache.popitem(last=False)


def _fallback(question):
    """模型不可用时的降级：规则直答 → 退化为纯检索列表。"""
    r = _run_agent.get("router")
    if r:
        try:
            ans = r(question)
            if ans:
                return ans, "rule"
        except Exception:
            pass
    try:
        import filter_search
        res, p, sem, n, reasons = filter_search.search_filtered(question, 3)
        if not res:
            return "当前模型不可用，且没有检索到匹配岗位。", "search"
        lines = ["当前模型不可用，下面是检索到的岗位（未做归纳）："]
        for s, m in res:
            lines.append(f"- {m.get('company')} | {m.get('title')} | {m.get('salary')} | {m.get('exp')}")
        return "\n".join(lines), "search"
    except Exception:
        return "服务降级：模型与检索均不可用。", "none"


def _pct(xs, p):
    if not xs:
        return None
    xs = sorted(xs)
    i = min(len(xs) - 1, int(round((len(xs) - 1) * p)))
    return round(xs[i], 3)


@app.get("/health")
def health():
    return {
        "status": "ok" if _ready["value"] else "warming",
        "ready": _ready["value"],
        "uptime": round(time.time() - _t0, 1),
        "concurrency_limit": CONCURRENCY,
        "auth_required": bool(ACCESS_KEY),
    }


@app.get("/metrics")
def metrics(request: Request):
    if not _auth_ok(request):
        _stats["auth_denied"] += 1
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    with _lat_lock:
        xs = list(_lat)
    return {
        **_stats,
        "latency_all": {"p50": _pct(xs, 0.5), "p95": _pct(xs, 0.95), "p99": _pct(xs, 0.99), "n": len(xs)},
    }


GOAL_WORDS = ("差距", "最合适", "最适合", "推荐", "应该投", "能投哪些")


def _goal_like(q):
    return any(w in q for w in GOAL_WORDS)


def _run_goal(q):
    env = dict(os.environ)
    sal = re.search(r"(\d+)\s*[kK]", q)
    env.update({
        "GOAL_TARGET": "5",
        "GOAL_GAP": os.environ.get("JD_GOAL_GAP", "0.6"),
        "GOAL_SALARY": str(int(sal.group(1)) if sal else 20),
        "GOAL_TEXT": q[:120],
        "PYTHONIOENCODING": "utf-8",
    })
    root = os.path.dirname(HERE)
    subprocess.run([sys.executable, os.path.join(HERE, "agent_loop.py")], cwd=root, env=env,
                   timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return json.load(open(os.path.join(root, "data", "agent_loop_last.json"), encoding="utf-8"))


@app.post("/ask")
def ask(payload: dict, request: Request):
    t0 = time.time()
    q = (payload or {}).get("question") or ""
    resume = (payload or {}).get("resume") or ""
    history = (payload or {}).get("history") or []

    if not _auth_ok(request):
        _stats["auth_denied"] += 1
        _audit({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "status": 401,
                "q": mask(q)[:80], "key": "bad" if request.headers.get("x-api-key") else "missing"})
        return JSONResponse({"error": "unauthorized"}, status_code=401)

    _stats["requests"] += 1
    if not q.strip():
        _stats["errors"] += 1
        return JSONResponse({"error": "question 为空"}, status_code=400)

    if _goal_like(q):
        try:
            rows = _run_goal(q)
            lines = ["按差距找的 %d 个岗位：" % len(rows)]
            for i, r in enumerate(rows[:5], 1):
                lines.append("%d. %s｜%s｜%s｜差距 %.2f" % (i, r.get("company"), r.get("title"),
                                                        r.get("salary") or "面议", r.get("gap", 0)))
            _audit({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "status": 200, "goal": q[:80], "rows": len(rows)})
            dt = time.time() - t0
            with _lat_lock:
                _lat.append(dt)
            return {"answer": "\n".join(lines), "cached": False, "degraded": False, "elapsed": round(dt, 3)}
        except Exception as e:
            _stats["errors"] += 1
            _stats["degraded"] += 1
            _audit({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "status": 500, "goal": q[:80], "error": str(e)[:100]})
            # 失败回落普通路径

    key = _cache_key(q, resume, history)
    hit = _cache_get(key)
    if hit is not None:
        _stats["cache_hits"] += 1
        dt = time.time() - t0
        with _lat_lock:
            _lat.append(dt)
        _audit({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "status": 200, "q": mask(q)[:80],
                "ms": round(dt * 1000), "cached": True, "degraded": False})
        return {"answer": mask(hit), "cached": True, "degraded": False, "elapsed": round(dt, 3)}

    degraded = False
    try:
        with _sem:
            if FAIL_MODE:
                raise RuntimeError("forced failure (JD_AGENT_FAIL=1)")
            answer, trace = _run_agent["f"](q, resume_text=resume, history=[tuple(x) if isinstance(x, list) else x for x in history], verbose=False)
    except Exception:
        _stats["errors"] += 1
        degraded = True
        _stats["degraded"] += 1
        answer, _how = _fallback(q)

    answer = mask(answer)
    if not degraded:
        _cache_put(key, answer)
    dt = time.time() - t0
    with _lat_lock:
        _lat.append(dt)
    _audit({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "status": 200, "q": mask(q)[:80],
            "ms": round(dt * 1000), "cached": False, "degraded": degraded})
    return {"answer": answer, "cached": False, "degraded": degraded, "elapsed": round(dt, 3)}


def main():
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), log_level="warning")


if __name__ == "__main__":
    main()
