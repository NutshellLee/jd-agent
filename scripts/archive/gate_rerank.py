# -*- coding: utf-8 -*-
"""闸门实验：30 条软性查询 x top-10 池，教师 0/1/2 标注，比 NDCG@10"""
import json, os, sys, math, re, time, random
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from filter_search import search_filtered
from llm_backend import generate, stats

QWEN_DIR = os.path.join(ROOT, "models", "models--Qwen--Qwen3-Reranker-0.6B", "snapshot")
OUT = os.path.join(ROOT, "data", "_gate_rerank.json")


def teacher_labels(query, cands):
    blocks = []
    for i, m in enumerate(cands, 1):
        jd = re.sub(r"\s+", " ", (m.get("jd") or ""))[:700]
        blocks.append("%d. 公司:%s | 岗位:%s | 地点:%s | 薪资:%s\n%s" % (
            i, m.get("company"), m.get("title"), m.get("area"), m.get("salary"), jd))
    prompt = ("你是招聘搜索的相关性标注员。用户查询：%s\n\n"
              "下面 10 个候选岗位。为每个岗位打相关性分，规则：\n"
              "- 2 = 直接相关，这个岗位就是用户想找的（方向、技能、资历对得上）\n"
              "- 1 = 部分相关，方向沾边但核心要求没对上\n"
              "- 0 = 不相关\n\n"
              "只输出一个 JSON 数组，10 个整数按序号 1-10 顺序，例如 [2,0,1,2,1,0,2,1,0,2]。不要解释。\n\n%s") % (
        query, "\n\n".join(blocks))
    out = generate(prompt, temperature=0.0, no_thinking=True, retries=3)
    m = re.search(r"\[[^\]]*\]", out)
    if not m:
        return None
    try:
        arr = json.loads(m.group(0).replace("，", ","))
    except Exception:
        arr = [int(x) for x in re.findall(r"[012]", m.group(0))]
    if len(arr) != len(cands):
        return None
    return [max(0, min(2, int(x))) for x in arr]


def ndcg(labels_in_order, k=10):
    dcg = sum((2 ** l - 1) / math.log2(i + 2) for i, l in enumerate(labels_in_order[:k]))
    ideal = sorted(labels_in_order, reverse=True)[:k]
    idcg = sum((2 ** l - 1) / math.log2(i + 2) for i, l in enumerate(ideal))
    return dcg / idcg if idcg > 0 else 0.0


_Q3 = {}


def qwen3_scores(query, cands):
    if not os.path.isdir(QWEN_DIR):
        return None
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    if "m" not in _Q3:
        tok = AutoTokenizer.from_pretrained(QWEN_DIR, padding_side="left")
        mdl = AutoModelForCausalLM.from_pretrained(QWEN_DIR, torch_dtype=torch.float16).cuda().eval()
        _Q3["m"] = (tok, mdl,
                    tok.convert_tokens_to_ids("no"), tok.convert_tokens_to_ids("yes"),
                    tok.encode("<|im_start|>system\nJudge whether the Document meets the requirements based on the Query and the Instruct provided. Note that the answer can only be \"yes\" or \"no\".<|im_end|>\n<|im_start|>user\n", add_special_tokens=False),
                    tok.encode("<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n", add_special_tokens=False))
    tok, mdl, fid, tid, pre, suf = _Q3["m"]
    instr = "Given a web search query, retrieve relevant passages that answer the query"
    out = []
    with torch.no_grad():
        for m in cands:
            doc = (m.get("company") or "") + " | " + (m.get("title") or "") + " | " + (m.get("jd") or "")[:700]
            body = "<Instruct>: %s\n<Query>: %s\n<Document>: %s" % (instr, query, doc)
            ids = (pre + tok.encode(body, add_special_tokens=False) + suf)[:1024]
            logits = mdl(torch.tensor([ids]).cuda()).logits[0, -1, :]
            out.append(torch.softmax(logits[[fid, tid]].float(), dim=0)[1].item())
    return out


def bge_order_fn(query, cands):
    from rerank import rerank
    by_url = {m.get("url"): i for i, m in enumerate(cands)}
    res = rerank(query, cands, k=len(cands), top_n=len(cands))
    order = [by_url[u] for u in [m.get("url") for m in res] if u in by_url]
    return order if len(order) == len(cands) else None


def main():
    rules = json.load(open(os.path.join(ROOT, "data", "eval_soft_gt.json"), encoding="utf-8"))
    rows = []
    for i, r in enumerate(rules):
        q = r["query"]
        t0 = time.time()
        res, p, sem, n, reasons = search_filtered(q, 10)
        cands = [m for _, m in res]
        labels = None
        for attempt in range(3):
            labels = teacher_labels(q, cands)
            if labels is not None:
                break
            time.sleep(2)
        if labels is None:
            print("SKIP teacher failed:", q, flush=True)
            continue
        n10 = list(range(len(cands)))
        nd = ndcg([labels[j] for j in n10])
        bo = bge_order_fn(q, cands)
        nb = ndcg([labels[j] for j in bo]) if bo else None
        to = sorted(range(len(cands)), key=lambda j: (-labels[j], j))
        nt = ndcg([labels[j] for j in to])
        qs = qwen3_scores(q, cands)
        nq = ndcg([labels[j] for j in sorted(range(len(cands)), key=lambda j: (-qs[j], j))]) if qs else None
        rows.append({"id": r["id"], "query": q, "labels": labels,
                     "ndcg_no_rerank": round(nd, 4),
                     "ndcg_bge": None if nb is None else round(nb, 4),
                     "ndcg_teacher": round(nt, 4),
                     "ndcg_qwen3": None if nq is None else round(nq, 4),
                     "secs": round(time.time() - t0, 1)})
        print("[%d/%d] %s  no=%.3f bge=%s teacher=%.3f  %.0fs" % (
            i + 1, len(rules), q, nd,
            "-" if nb is None else "%.3f" % nb, nt, time.time() - t0), flush=True)
        json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("DONE", len(rows), "stats:", stats(), flush=True)


if __name__ == "__main__":
    main()
