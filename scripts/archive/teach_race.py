#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""演示：20 个请求同时进来，懒加载不加锁会加载几次？
不加锁 vs 加锁，两个版本各跑一次，打出"模型被加载了几次"。
"""
import threading, time

# ============ 版本一：不加锁 ============
model_v1 = None
load_count_v1 = 0

def _load_v1():
    """第一次调用才加载，之后直接返回已加载的；这就是"懒加载" """
    global model_v1, load_count_v1
    if model_v1 is not None:      # 已有，直接用
        return model_v1
    load_count_v1 += 1            # 计数：加载了几次
    time.sleep(0.2)               # 假装加载模型要 0.2 秒
    model_v1 = "模型"
    return model_v1

# ============ 版本二：加锁 ============
model_v2 = None
load_count_v2 = 0
_lock = threading.Lock()          # 锁放在模块级，全进程共用这一把

def _load_v2():
    global model_v2, load_count_v2
    if model_v2 is not None:      # 第一次检查：不加锁，快的路径
        return model_v2
    with _lock:                   # 没有才抢锁
        if model_v2 is not None:  # 第二次检查：可能在我等锁时别人已加载完
            return model_v2
        load_count_v2 += 1
        time.sleep(0.2)
        model_v2 = "模型"
        return model_v2

def run(loader):
    threads = [threading.Thread(target=loader) for _ in range(20)]
    for t in threads: t.start()
    for t in threads: t.join()

run(_load_v1)
print("不加锁：20 个并发请求，模型被加载了 %d 次" % load_count_v1)
run(_load_v2)
print("加锁  ：20 个并发请求，模型被加载了 %d 次" % load_count_v2)
