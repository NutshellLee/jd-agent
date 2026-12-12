#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""终端客户端：单进程直接跑 Agent，不起服务、不占端口"""
import json, os, sys, time
import warnings
warnings.filterwarnings("ignore", message=".*pkg_resources.*")

from rich.console import Console
from rich.markdown import Markdown
from rich.text import Text
from prompt_toolkit import PromptSession
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.styles import Style

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")

from agent import run_agent, tool_parse_resume
from session import Session

JD_COUNT = 1535  # data/jd_final_new.json 的条数
console = Console()

LOGO = [
    "     ██╗██████╗        █████╗  ██████╗ ███████╗███╗   ██╗████████╗",
    "     ██║██╔══██╗      ██╔══██╗██╔════╝ ██╔════╝████╗  ██║╚══██╔══╝",
    "     ██║██║  ██║█████╗███████║██║  ███╗█████╗  ██╔██╗ ██║   ██║",
    "██   ██║██║  ██║╚════╝██╔══██║██║   ██║██╔══╝  ██║╚██╗██║   ██║",
    "╚█████╔╝██████╔╝      ██║  ██║╚██████╔╝███████╗██║ ╚████║   ██║",
    " ╚════╝ ╚═════╝       ╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝  ╚═══╝   ╚═╝",
]
LOGO_STYLES = ["bold #8effb0", "#7ee787", "#6fdc7a", "#5fca6d", "#4fb860", "#3fa053"]


def splash():
    console.print()
    for line, style in zip(LOGO, LOGO_STYLES):
        console.print(Text(line.rstrip(), style=style))
    console.print()
    console.print(Text("  深圳 AI 岗位助手", style="bold") + Text(" · %d 条 JD" % JD_COUNT, style="dim"))
    console.print(Text("  " + "─" * 62, style="dim"))
    console.print(Text("  直接提问 · /resume 选简历 · ↑↓ 历史 · Ctrl+C 退出", style="dim"))
    console.print()


def log_trace(sid, question, answer, secs, trace):
    try:
        rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "session": sid,
               "question": question, "answer": (answer or "")[:300],
               "elapsed_ms": int(secs * 1000), "trace": trace}
        data_dir = os.path.join(HERE, "..", "data")
        os.makedirs(data_dir, exist_ok=True)
        with open(os.path.join(data_dir, "traces.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass


def choose_backend():
    """启动时选模型后端：← → 切换，Enter 确认。已由入口指定则直接返回。"""
    default = (os.environ.get("JD_LLM_BACKEND") or "api").strip().lower()
    if default not in ("local", "api"):
        default = "api"
    if os.environ.get("JD_BACKEND_FIXED") == "1":
        return default
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return default
    try:
        from prompt_toolkit import Application
        from prompt_toolkit.key_binding import KeyBindings
        from prompt_toolkit.layout import Layout, Window
        from prompt_toolkit.layout.containers import HSplit
        from prompt_toolkit.layout.controls import FormattedTextControl

        options = [("本地 9B", "local"), ("API", "api")]
        state = {"i": 0 if default == "local" else 1}

        def render():
            out = [
                ("fg:#7ee787 bold", "  jd-agent"),
                ("fg:#6e7781", "  深圳 AI 岗位助手\n"),
                ("fg:#6e7781", "  " + "─" * 66 + "\n\n"),
                ("fg:#c9d1d9", "  本次对话用哪个模型？\n"),
                ("fg:#6e7781", "  本地 9B 离线、免费、不需要网络，回答质量略低；\n"
                              "  API 需要联网，回答质量更高，按量有少量费用。\n\n"),
            ]
            for i, (label, _) in enumerate(options):
                out.append(("bg:#7ee787 fg:#0d1117 bold" if i == state["i"] else "fg:#8b949e",
                            "  " + label + "  "))
                out.append(("", "    "))
            return out

        kb = KeyBindings()

        @kb.add("left")
        def _(event):
            state["i"] = 0

        @kb.add("right")
        def _(event):
            state["i"] = 1

        @kb.add("enter")
        def _(event):
            event.app.exit(result=options[state["i"]][1])

        @kb.add("c-c")
        def _(event):
            event.app.exit(result=default)

        control = FormattedTextControl(render, focusable=True)
        root = HSplit([Window(control, dont_extend_height=True, always_hide_cursor=True)])
        app = Application(layout=Layout(root), key_bindings=kb, full_screen=False, erase_when_done=True)
        return app.run() or default
    except Exception:
        return default



def print_answer(ans):
    """按行上色：标题绿、编号青、来源灰、薪资高亮、正文浅灰。"""
    import re as _re
    for line in (ans or "").splitlines():
        s = line.strip()
        if not s:
            console.print()
            continue
        if s.startswith("#"):
            console.print(Text(s.lstrip("# ").strip(), style="bold #7ee787"))
            continue
        if "来源：" in s:
            console.print(Text(line, style="fg:#6e7781"))
            continue
        t = Text(line, style="fg:#c9d1d9")
        import re as _re2
        _m = _re2.match(r"^· \[(满足|部分|不满足)\]", s)
        if _m:
            _color = {"满足": "#7ee787", "部分": "#ffa657", "不满足": "#ff7b72"}[_m.group(1)]
            _a = line.find("[")
            _b = line.find("]")
            t.stylize("bold " + _color, _a, _b + 1)
            t.stylize("bold #e6edf3", _b + 2, len(line))
        elif s.startswith(("目标岗位：", "要求核对", "建议：")):
            t.stylize("bold #7ee787", 0, len(line))
        elif s.startswith(("岗位依据：", "简历依据：")):
            _c = line.find("：") + 1
            t.stylize("fg:#6e7781", 0, _c)
        m = _re.match(r"^\s*(\d+)[.、]", line)
        if m:
            t.stylize("bold #79c0ff", 0, m.end())
        for mm in _re.finditer(r"\d+-\d+K", line):
            t.stylize("bold #ffa657", mm.start(), mm.end())
        console.print(t)



def pick_resume():
    """选简历文件：优先 tkinter 对话框，没有就用 PowerShell 的 WinForms 对话框。"""
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askopenfilename(
            title="选择简历文件",
            filetypes=[("简历", "*.docx *.txt"), ("所有文件", "*.*")])
        root.destroy()
        if path:
            return path
    except Exception:
        pass
    try:
        import subprocess
        cmd = ("Add-Type -AssemblyName System.Windows.Forms;"
               "$f=New-Object System.Windows.Forms.OpenFileDialog;"
               "$f.Title='选择简历文件';"
               "$f.Filter='简历|*.docx;*.txt|所有文件|*.*';"
               "if($f.ShowDialog() -eq 'OK'){$f.FileName}else{''}")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                             capture_output=True, text=True, timeout=180)
        return (out.stdout or "").strip()
    except Exception:
        return ""


def main():
    sid = sys.argv[1] if len(sys.argv) > 1 else "terminal"
    os.system("cls" if os.name == "nt" else "clear")
    backend = choose_backend()
    os.environ["JD_LLM_BACKEND"] = backend
    console.print(Text("模型后端：" + ("本地 9B" if backend == "local" else "API"), style="dim"))
    splash()

    resume = ""
    sess = Session()
    last = {"t": ""}
    first = {"done": False}

    exit_state = {"on": False}

    def toolbar():
        backend = (os.environ.get("JD_LLM_BACKEND") or "api").strip().lower()
        name = "本地 9B" if backend == "local" else "API"
        parts = ["jd-agent", "%d 条 JD" % JD_COUNT, "当前后端 " + name]
        out = [("", "  │  ".join(parts) + "        ")]
        if exit_state["on"]:
            out.append(("bg:#7ee787 fg:#0d1117 bold", " 退出 "))
        else:
            out.append(("fg:#6e7781", " 退出 "))
        return out

    def plain_ask():
        raw = sys.stdin.buffer.readline()
        if not raw:
            raise EOFError
        return raw.decode("utf-8", "replace").strip()

    if sys.stdin.isatty() and sys.stdout.isatty():
        from prompt_toolkit.filters import Condition
        from prompt_toolkit.key_binding import KeyBindings

        kb = KeyBindings()

        @kb.add("down")
        def _(event):
            if event.current_buffer.text:
                return
            exit_state["on"] = True
            event.app.invalidate()

        @kb.add("up", filter=Condition(lambda: exit_state["on"]))
        def _(event):
            exit_state["on"] = False
            event.app.invalidate()

        @kb.add("enter", filter=Condition(lambda: exit_state["on"] and not session.default_buffer.text))
        def _(event):
            event.app.exit(exception=KeyboardInterrupt())

        session = PromptSession(
            history=InMemoryHistory(),
            bottom_toolbar=toolbar,
            key_bindings=kb,
            style=Style.from_dict({"prompt": "bold #7ee787", "bottom-toolbar": "bg:#161616 #7a7a7a"}))

        def ask():
            exit_state["on"] = False
            return session.prompt([("class:prompt", "› ")]).strip()
    else:
        ask = plain_ask

    while True:
        try:
            line = ask()
        except (EOFError, KeyboardInterrupt):
            console.print()
            break
        except Exception as _e:
            if "console" in str(_e).lower() or "NoConsoleScreenBuffer" in type(_e).__name__:
                ask = plain_ask
                console.print(Text("（当前终端不支持富文本输入，已切到普通输入）", style="dim"))
                continue
            raise
        if not line:
            continue
        if line in ("exit", "quit"):
            break
        if line.strip().lower() in ("/resume", "/简历"):
            path = pick_resume()
            if not path:
                console.print(Text("没选文件。也可以直接输入简历路径。", style="dim"))
                continue
            line = '"%s"' % path
        p = line.strip('"').strip("'")
        if os.path.exists(p):
            r = tool_parse_resume(p)
            if "error" in r:
                console.print(Text("解析失败：%s" % r["error"], style="bold red"))
            else:
                resume = r.get("text", "")
                console.print()
                console.print(Text("简历已解析：%d 字 · %s" % (r.get("chars", 0), r.get("summary", "")), style="dim"))
                console.print()
            continue
        if not first["done"]:
            try:
                from stat_router import try_answer
                _routed = try_answer(line)
            except Exception:
                _routed = None
            if not _routed:
                console.print()
                console.print(Text("首次提问要加载模型，会慢一些…", style="dim"))
                console.print()
            import warnings
            warnings.filterwarnings("ignore", message=".*torch_dtype.*")
            try:
                from transformers.utils import logging as _tfl
                _tfl.disable_progress_bar()
            except Exception:
                pass
            first["done"] = True
        t0 = time.time()
        try:
            from llm_backend import stats as _llm_stats
            _s0 = _llm_stats()
        except Exception:
            _s0 = None
        try:
            q2 = sess.rewrite(line)
        except Exception:
            q2 = line
        if q2 != line:
            console.print()
            console.print(Text("按上下文理解：%s" % q2, style="dim"))
            console.print()
        try:
            ans, trace = run_agent(q2, resume, sess.history(), verbose=False)
        except Exception as e:
            console.print(Text("请求失败：%s" % e, style="bold red"))
            continue
        secs = time.time() - t0
        console.print(Text("─" * 64, style="fg:#30363d"))
        console.print()
        try:
            print_answer(ans or "(空)")
        except Exception:
            console.print(Text(ans or "(空)"))
        console.print()
        tools_used = [t.get("tool") for t in (trace or []) if t.get("tool")]
        parts = ["耗时 %.1f 秒" % secs]
        if tools_used:
            parts.append("工具 %d 次" % len(tools_used))
        if _s0 is not None:
            try:
                _s1 = _llm_stats()
                dcalls = _s1["calls"] - _s0["calls"]
                dcost = _s1["cny"] - _s0["cny"]
                if dcalls:
                    parts.append("模型 %d 次" % dcalls)
                if dcost > 0:
                    parts.append("约 ¥%.4f" % dcost)
            except Exception:
                pass
        console.print(Text("  " + " · ".join(parts), style="fg:#7ee787"))
        console.print()
        last["t"] = "%.1fs" % secs
        sess.add(line, ans, trace)
        log_trace(sid, line, ans, secs, trace)


if __name__ == "__main__":
    main()
