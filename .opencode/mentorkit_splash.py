#!/usr/bin/env python3
"""Optional native MentorKit installation splash (stdlib Tkinter only).

The installer invokes this after successful installation. A missing display or
Tkinter installation is a soft failure so the caller can render its terminal UI.
"""
from __future__ import annotations

import argparse
import math
import time
from pathlib import Path

WIDTH = 1000
HEIGHT = 440
BG = "#070D1B"
BLUE = "#18A8F8"
CYAN = "#19D7E5"
VIOLET = "#815BFF"
TEXT = "#F4F7FF"
MUTED = "#9EACC4"
GREEN = "#59E39A"
FADE_IN_MS = 700
FADE_OUT_MS = 5000
ANIMATION_INTERVAL_MS = 40


def _gradient(canvas, width: int, height: int) -> None:
    """Paint a subtle navy gradient without Pillow or other dependencies."""
    top = (7, 13, 27)
    bottom = (10, 23, 48)
    for y in range(0, height, 4):
        ratio = y / max(height - 1, 1)
        rgb = tuple(round(a + (b - a) * ratio) for a, b in zip(top, bottom))
        color = "#%02x%02x%02x" % rgb
        canvas.create_rectangle(0, y, width, y + 4, fill=color, outline=color)


def _rounded_rect(canvas, x1, y1, x2, y2, radius, **kwargs):
    points = [
        x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
        x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
        x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=18, **kwargs)


def _draw_network(canvas, phase: float) -> None:
    nodes = [
        (770, 54), (855, 35), (940, 78), (810, 125), (900, 145),
        (970, 195), (760, 210), (850, 245), (930, 285), (995, 330),
        (795, 350), (885, 390),
    ]
    edges = [
        (0, 1), (1, 2), (0, 3), (1, 3), (1, 4), (2, 4), (2, 5),
        (3, 4), (3, 6), (3, 7), (4, 5), (4, 7), (4, 8), (5, 8),
        (5, 9), (6, 7), (6, 10), (7, 8), (7, 10), (7, 11),
        (8, 9), (8, 11), (10, 11),
    ]
    for a, b in edges:
        x1, y1 = nodes[a]
        x2, y2 = nodes[b]
        canvas.create_line(x1, y1, x2, y2, fill="#123B70", width=5, tags="network")
        canvas.create_line(x1, y1, x2, y2, fill="#1769B8", width=1, tags="network")
    for index, (x, y) in enumerate(nodes):
        pulse = (math.sin(phase + index * 0.72) + 1) / 2
        radius = 2.5 + pulse * 2.5
        canvas.create_oval(x - radius - 5, y - radius - 5, x + radius + 5, y + radius + 5,
                           outline="#123D76", width=1, tags="pulse")
        canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                           fill=CYAN if index % 3 else VIOLET, outline="", tags="pulse")


def _draw_logo(canvas) -> None:
    # A clean geometric M mark inspired by the supplied visual reference.
    segments = [
        ([300, 150, 324, 105, 348, 105, 372, 145], BLUE),
        ([372, 145, 396, 105, 420, 105, 444, 150], VIOLET),
    ]
    for points, color in segments:
        canvas.create_line(*points, fill="#123D83", width=17, smooth=True,
                           capstyle="round", joinstyle="round")
        canvas.create_line(*points, fill=color, width=10, smooth=True,
                           capstyle="round", joinstyle="round")
    canvas.create_text(470, 119, text="Mentor", fill=TEXT, anchor="w",
                       font=("TkDefaultFont", 37, "bold"))
    canvas.create_text(602, 119, text="Kit", fill=BLUE, anchor="w",
                       font=("TkDefaultFont", 37, "bold"))
    canvas.create_text(472, 157, text="ODD Engineering Workflow", fill="#C5D2E8",
                       anchor="w", font=("TkDefaultFont", 13))


def _draw_stages(canvas) -> None:
    stages = [
        ("◇", "Autorizar"), ("⌕", "Explorar"), ("▤", "Planificar"),
        ("⚙", "Implementar"), ("✓", "Verificar"), ("➤", "Entregar"),
    ]
    left, right = 95, 905
    step = (right - left) / (len(stages) - 1)
    for i, (symbol, label) in enumerate(stages):
        x = left + i * step
        if i < len(stages) - 1:
            nx = left + (i + 1) * step
            canvas.create_line(x + 22, 260, nx - 22, 260, fill="#1D477A", width=2)
        active = i == 0
        fill = "#0E3765" if active else "#0D1B34"
        outline = BLUE if active else "#29476D"
        canvas.create_oval(x - 19, 241, x + 19, 279, fill=fill, outline=outline, width=2)
        canvas.create_text(x, 260, text=symbol, fill=CYAN if active else "#AFC4E5",
                           font=("TkDefaultFont", 15, "bold"))
        canvas.create_text(x, 296, text=label, fill=TEXT if active else MUTED,
                           font=("TkDefaultFont", 10))


def render(repo: str, branch: str, project: str, contexts: str, version: str,
           duration_ms: int = 6500) -> int:
    try:
        import tkinter as tk
    except Exception:
        return 2

    try:
        root = tk.Tk()
        root.title("MentorKit — Installation complete")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=BG)
        screen_w, screen_h = root.winfo_screenwidth(), root.winfo_screenheight()
        # Keep the designed composition intact. Small displays use the
        # terminal fallback instead of showing a clipped or unreadable window.
        if screen_w < WIDTH + 40 or screen_h < HEIGHT + 80:
            root.destroy()
            return 2
        width, height = WIDTH, HEIGHT
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        root.geometry(f"{width}x{height}+{x}+{y}")
        canvas = tk.Canvas(root, width=width, height=height, bg=BG,
                           highlightthickness=0, bd=0)
        canvas.pack(fill="both", expand=True)
        _gradient(canvas, width, height)
        _rounded_rect(canvas, 1, 1, width - 2, height - 2, 18,
                      fill="", outline="#23456E", width=1)
        # Window controls and subtle top edge.
        for cx, color in ((25, "#FF6473"), (47, "#FFC45C"), (69, "#48D99A")):
            canvas.create_oval(cx - 5, 15, cx + 5, 25, fill=color, outline="")
        canvas.create_text(width - 25, 20, text="×", fill="#8193AF",
                           font=("TkDefaultFont", 17), tags="close")
        canvas.tag_bind("close", "<Button-1>", lambda _event: root.destroy())

        _draw_logo(canvas)
        _draw_network(canvas, 0.4)
        _draw_stages(canvas)

        # Completion is real before this window opens; the full bar is not a
        # simulation of installation work.
        canvas.create_text(55, 350, text="INSTALACIÓN COMPLETADA",
                           fill=GREEN, anchor="w", font=("TkDefaultFont", 10, "bold"))
        canvas.create_text(width - 55, 350, text=version, fill=MUTED,
                           anchor="e", font=("TkDefaultFont", 9))
        _rounded_rect(canvas, 55, 365, width - 55, 372, 4,
                      fill="#172944", outline="")
        _rounded_rect(canvas, 55, 365, width - 55, 372, 4,
                      fill=BLUE, outline="")
        canvas.create_text(55, 395, text=f"{repo}  ·  {branch}",
                           fill="#B8C7DD", anchor="w", font=("TkDefaultFont", 9))
        project_name = Path(project).name or project
        context_label = contexts if len(contexts) <= 42 else contexts[:39] + "..."
        canvas.create_text(width - 55, 395, text=f"{project_name}  ·  {context_label}",
                           fill="#8295B2", anchor="e", font=("TkDefaultFont", 8))

        # Allow dragging the frameless splash and closing with Escape.
        drag = {"x": 0, "y": 0}
        def start_drag(event):
            drag["x"], drag["y"] = event.x_root - root.winfo_x(), event.y_root - root.winfo_y()
        def move_drag(event):
            root.geometry(f"+{event.x_root - drag['x']}+{event.y_root - drag['y']}")
        canvas.bind("<ButtonPress-1>", start_drag)
        canvas.bind("<B1-Motion>", move_drag)
        root.bind("<Escape>", lambda _event: root.destroy())

        # Tk window alpha is supported by the common Windows, macOS and
        # compositing Linux window managers. If a WM rejects it, keep the
        # splash usable and skip opacity transitions rather than failing.
        alpha_state = {"supported": True}
        try:
            root.attributes("-alpha", 0.0)
        except Exception:
            alpha_state["supported"] = False

        started = time.monotonic()

        def animate():
            if not root.winfo_exists():
                return

            elapsed_ms = (time.monotonic() - started) * 1000
            canvas.delete("pulse")
            _draw_network(canvas, elapsed_ms / 1000 * 2.1)

            if elapsed_ms < FADE_IN_MS:
                opacity = elapsed_ms / FADE_IN_MS
            elif elapsed_ms < FADE_IN_MS + duration_ms:
                opacity = 1.0
            else:
                fade_out_elapsed = elapsed_ms - FADE_IN_MS - duration_ms
                opacity = max(0.0, 1.0 - fade_out_elapsed / FADE_OUT_MS)

            if alpha_state["supported"]:
                try:
                    root.attributes("-alpha", opacity)
                except Exception:
                    alpha_state["supported"] = False

            if elapsed_ms >= FADE_IN_MS + duration_ms + FADE_OUT_MS:
                root.destroy()
                return
            root.after(ANIMATION_INTERVAL_MS, animate)

        root.after(ANIMATION_INTERVAL_MS, animate)
        root.mainloop()
        return 0
    except Exception:
        try:
            root.destroy()
        except Exception:
            pass
        return 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="MentorKit graphical success splash")
    parser.add_argument("--repo", default="thewild001/MentorKit")
    parser.add_argument("--branch", default="main")
    parser.add_argument("--project", default=str(Path.cwd()))
    parser.add_argument("--contexts", default="OpenCode")
    parser.add_argument("--version", default="v1.0.0")
    parser.add_argument("--duration-ms", type=int, default=6500,\n                        help="Tiempo visible entre el fade-in y el fade-out")
    args = parser.parse_args(argv)
    return render(args.repo, args.branch, args.project, args.contexts,
                  args.version, max(1500, min(args.duration_ms, 30000)))


if __name__ == "__main__":
    raise SystemExit(main())
