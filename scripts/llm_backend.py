
# -*- coding: utf-8 -*-
"""统一生成后端：调用 DeepSeek API（本地 llama.cpp 被系统策略拦截后的替代）"""
import os, sys, io, json, time, urllib.request

if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def _api_key():
    p = os.environ.get("DSH_CREDENTIALS") or os.path.expanduser("~/.dsh/.credentials.yaml")
    with open(p, encoding='utf-8') as f:
        for line in f:
            if 'DEEPSEEK_API_KEY' in line:
                return line.split(':', 1)[1].strip()
    raise RuntimeError('no api key')

_API = "https://api.deepseek.com/chat/completions"
_MODEL = "deepseek-flash"
_COST = {"prompt": 0, "completion": 0, "calls": 0}

_LOCAL = {"llm": None}


def _backend():
    return (os.environ.get("JD_LLM_BACKEND") or "api").strip().lower()


def _local_llm():
    if _LOCAL["llm"] is None:
        import importlib.util
        spec = importlib.util.find_spec("llama_cpp")
        libdir = os.path.join(os.path.dirname(spec.origin), "lib")
        if os.path.isdir(libdir):
            os.environ["PATH"] = libdir + os.pathsep + os.environ.get("PATH", "")
            try:
                os.add_dll_directory(libdir)
            except Exception:
                pass
        from llama_cpp import Llama
        path = os.environ.get("JD_LOCAL_MODEL") or r"D:\Study\projects\voice-rag\models\Qwen3.5-9B-Q4_K_M.gguf"
        _LOCAL["llm"] = Llama(model_path=path, n_ctx=int(os.environ.get("JD_LLM_CTX", "32768")), n_gpu_layers=-1, verbose=False)
    return _LOCAL["llm"]


def _generate_local(prompt, temperature, system):
    llm = _local_llm()
    msgs = []
    if system:
        msgs.append({"role": "system", "content": system})
    msgs.append({"role": "user", "content": prompt})
    out = llm.create_chat_completion(messages=msgs, temperature=temperature, max_tokens=-1)
    return (out["choices"][0]["message"].get("content") or "").strip()


def generate(prompt, temperature=0.3, system=None, retries=3, no_thinking=False, model=None):
    if _backend() == "local":
        return _generate_local(prompt, temperature, system)
    msgs = []
    if system:
        msgs.append({"role": "system", "content": system})
    msgs.append({"role": "user", "content": prompt})
    payload = {
        "model": model or _MODEL,
        "messages": msgs,
        "temperature": temperature,
    }
    if no_thinking:
        payload["thinking"] = {"type": "disabled"}
    body = json.dumps(payload).encode('utf-8')
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(_API, data=body, headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + _api_key(),
            })
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode('utf-8'))
            u = data.get('usage', {})
            _COST["prompt"] += u.get('prompt_tokens', 0)
            _COST["completion"] += u.get('completion_tokens', 0)
            _COST["calls"] += 1
            content = (data['choices'][0]['message']['content'] or '').strip()
            if not content:
                last = RuntimeError('empty content from api')
                time.sleep(2 * (attempt + 1))
                continue
            return content
        except Exception as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f'api failed: {last}')

def stats():
    # deepseek-flash 非峰值：输入 0.15 / 输出 0.60 美元每百万 token
    cost = _COST["prompt"]/1e6*0.15 + _COST["completion"]/1e6*0.60
    return {**_COST, "usd": round(cost, 4), "cny": round(cost*7.2, 3)}

if __name__ == "__main__":
    t0 = time.time()
    out = generate("用一句话介绍你自己。")
    print(out)
    print(f"[{time.time()-t0:.1f}s]", stats())
