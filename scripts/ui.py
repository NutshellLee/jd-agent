#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""终端界面共用元素：大 logo。"""

LOGO = [
    "     ██╗██████╗        █████╗  ██████╗ ███████╗███╗   ██╗████████╗",
    "     ██║██╔══██╗      ██╔══██╗██╔════╝ ██╔════╝████╗  ██║╚══██╔══╝",
    "     ██║██║  ██║█████╗███████║██║  ███╗█████╗  ██╔██╗ ██║   ██║",
    "██   ██║██║  ██║╚════╝██╔══██║██║   ██║██╔══╝  ██║╚██╗██║   ██║",
    "╚█████╔╝██████╔╝      ██║  ██║╚██████╔╝███████╗██║ ╚████║   ██║",
    " ╚════╝ ╚═════╝       ╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝  ╚═══╝   ╚═╝",
]
LOGO_STYLES = ["bold #8effb0", "#7ee787", "#6fdc7a", "#5fca6d", "#4fb860", "#3fa053"]


def print_logo():
    try:
        import sys
        if not sys.stdout.isatty():
            return
        from rich.console import Console
        from rich.text import Text
        c = Console()
        for line, style in zip(LOGO, LOGO_STYLES):
            c.print(Text(line.rstrip(), style=style))
        c.print()
    except Exception:
        pass
