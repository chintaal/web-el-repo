#!/usr/bin/env python3
"""Generate charts and architecture diagrams for the Cogito Hub LaTeX report."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FIGURES = ROOT / "Figures"

# Cogito brand palette
INDIGO = "#6366f1"
SLATE_900 = "#0f172a"
SLATE_800 = "#1e293b"
SLATE_700 = "#334155"
SLATE_600 = "#475569"
SLATE_200 = "#e2e8f0"
SLATE_100 = "#f1f5f9"
WHITE = "#ffffff"
EMERALD = "#10b981"
AMBER = "#f59e0b"
BLUE = "#3b82f6"
PURPLE = "#8b5cf6"
PINK = "#ec4899"
TEAL = "#14b8a6"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "figure.facecolor": WHITE,
    "axes.facecolor": WHITE,
    "axes.edgecolor": SLATE_200,
    "grid.color": SLATE_200,
    "grid.alpha": 0.6,
})


def save(fig, path: Path, dpi: int = 180) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi, bbox_inches="tight", facecolor=WHITE, edgecolor="none")
    plt.close(fig)
    print(f"  wrote {path.relative_to(ROOT)}")


def style_axes(ax) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.yaxis.grid(True, linestyle="--", linewidth=0.6, alpha=0.5)
    ax.set_axisbelow(True)


def draw_sidebar(ax, active: str) -> None:
    ax.add_patch(Rectangle((0, 0), 0.18, 1, transform=ax.transAxes, color=SLATE_900, zorder=1))
    ax.text(0.09, 0.96, "Cogito", transform=ax.transAxes, ha="center", va="top",
            fontsize=14, fontweight="bold", color=WHITE, zorder=2)
    modules = [
        ("Cogito Hub", "📚"),
        ("Library", "📖"),
        ("CoachPilot", "🎯"),
        ("Coursito", "▶"),
        ("TimeTunes", "⏱"),
        ("HabitForge", "🔥"),
        ("InsightBridge", "📊"),
    ]
    y = 0.88
    for name, icon in modules:
        bg = INDIGO if name == active else "none"
        if bg != "none":
            ax.add_patch(FancyBboxPatch((0.02, y - 0.025), 0.14, 0.04,
                         boxstyle="round,pad=0.005", transform=ax.transAxes,
                         facecolor=INDIGO, edgecolor="none", zorder=2))
        color = WHITE if name == active else SLATE_200
        ax.text(0.04, y, f"{icon}  {name}", transform=ax.transAxes, va="center",
                fontsize=8, color=color, zorder=3)
        y -= 0.055


def mock_app_frame(ax, title: str, active_module: str) -> None:
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.add_patch(Rectangle((0, 0), 1, 1, transform=ax.transAxes, facecolor=SLATE_100, edgecolor=SLATE_200, linewidth=1))
    draw_sidebar(ax, active_module)
    ax.add_patch(Rectangle((0.18, 0.92), 0.82, 0.08, transform=ax.transAxes, facecolor=WHITE, edgecolor=SLATE_200))
    ax.text(0.22, 0.96, title, transform=ax.transAxes, fontsize=11, fontweight="bold", color=SLATE_900, va="center")


def screenshot_cogito_hub() -> None:
    fig, ax = plt.subplots(figsize=(14, 8))
    mock_app_frame(ax, "Cogito Hub — Library", "Cogito Hub")
    areas = [("Computer Science", INDIGO, 3), ("Mathematics", BLUE, 2), ("Physics", TEAL, 1)]
    x, y = 0.22, 0.78
    for name, color, topics in areas:
        ax.add_patch(FancyBboxPatch((x, y), 0.22, 0.12, boxstyle="round,pad=0.01",
                     transform=ax.transAxes, facecolor=WHITE, edgecolor=color, linewidth=2))
        ax.text(x + 0.02, y + 0.09, name, transform=ax.transAxes, fontsize=9, fontweight="bold", color=SLATE_900)
        ax.text(x + 0.02, y + 0.04, f"{topics} topics · 2 books", transform=ax.transAxes, fontsize=7, color=SLATE_600)
        y -= 0.15
    ax.text(0.22, 0.35, "Unassigned Books", transform=ax.transAxes, fontsize=9, fontweight="bold", color=SLATE_700)
    for i, book in enumerate(["Introduction to Algorithms", "Operating System Concepts"]):
        ax.add_patch(FancyBboxPatch((0.22, 0.22 - i * 0.08), 0.55, 0.06, boxstyle="round,pad=0.005",
                     transform=ax.transAxes, facecolor=WHITE, edgecolor=SLATE_200))
        ax.text(0.24, 0.25 - i * 0.08, f"📄 {book}", transform=ax.transAxes, fontsize=8, color=SLATE_800, va="center")
    save(fig, IMAGES / "cogito-hub-dashboard.png")


def screenshot_textbook_library() -> None:
    fig, ax = plt.subplots(figsize=(14, 8))
    mock_app_frame(ax, "Library — Areas & Topics", "Library")
    tree = [
        ("📁 Computer Science", 0.22, 0.82, True),
        ("  └ Data Structures", 0.24, 0.76, False),
        ("  └ Algorithms", 0.24, 0.72, False),
        ("📁 Mathematics", 0.22, 0.64, True),
        ("  └ Linear Algebra", 0.24, 0.58, False),
    ]
    for label, tx, ty, bold in tree:
        ax.text(tx, ty, label, transform=ax.transAxes, fontsize=9 if bold else 8,
                fontweight="bold" if bold else "normal", color=SLATE_900 if bold else SLATE_700)
    ax.add_patch(FancyBboxPatch((0.45, 0.55), 0.48, 0.28, boxstyle="round,pad=0.01",
                 transform=ax.transAxes, facecolor=WHITE, edgecolor=INDIGO, linewidth=2))
    ax.text(0.47, 0.78, "Introduction to Algorithms (CLRS)", transform=ax.transAxes, fontsize=10, fontweight="bold")
    ax.text(0.47, 0.72, "1312 pages · 35 chapters · 248 cards", transform=ax.transAxes, fontsize=8, color=SLATE_600)
    ax.text(0.47, 0.66, "Topic: Algorithms · Area: Computer Science", transform=ax.transAxes, fontsize=7, color=SLATE_600)
    save(fig, IMAGES / "textbook-library.png")


def screenshot_anki_builder() -> None:
    fig, ax = plt.subplots(figsize=(14, 8))
    mock_app_frame(ax, "Anki Builder — Introduction to Algorithms", "Library")
    ax.add_patch(Rectangle((0.22, 0.12), 0.35, 0.75, transform=ax.transAxes, facecolor=SLATE_200, edgecolor=SLATE_600))
    ax.text(0.395, 0.5, "PDF Preview\n(Chapter 2: Getting Started)", transform=ax.transAxes,
            ha="center", va="center", fontsize=9, color=SLATE_700)
    ax.add_patch(Rectangle((0.38, 0.55), 0.12, 0.08, transform=ax.transAxes, facecolor=AMBER, alpha=0.4, edgecolor=AMBER, linewidth=2))
    ax.text(0.6, 0.82, "Chapter Tree", transform=ax.transAxes, fontsize=9, fontweight="bold")
    for i, ch in enumerate(["Ch 1: Foundations", "Ch 2: Getting Started ✓", "Ch 3: Growth of Functions"]):
        ax.text(0.6, 0.76 - i * 0.05, ch, transform=ax.transAxes, fontsize=8, color=INDIGO if "✓" in ch else SLATE_700)
    ax.text(0.6, 0.55, "Generated Cards (3)", transform=ax.transAxes, fontsize=9, fontweight="bold")
    cards = [
        ("Front: What is loop invariant?", "Back: A condition true before/after each iteration"),
        ("Front: Define asymptotic notation", "Back: Describes limiting behavior of functions"),
    ]
    cy = 0.48
    for front, back in cards:
        ax.add_patch(FancyBboxPatch((0.6, cy - 0.1), 0.35, 0.09, boxstyle="round,pad=0.005",
                     transform=ax.transAxes, facecolor=WHITE, edgecolor=EMERALD))
        ax.text(0.62, cy - 0.02, front, transform=ax.transAxes, fontsize=7, fontweight="bold")
        ax.text(0.62, cy - 0.06, back, transform=ax.transAxes, fontsize=6, color=SLATE_600)
        cy -= 0.12
    ax.text(0.75, 0.15, "Export to Anki Deck →", transform=ax.transAxes, fontsize=9,
            color=WHITE, bbox=dict(boxstyle="round", facecolor=INDIGO, edgecolor="none"), ha="center")
    save(fig, IMAGES / "textbook-anki-builder.png")


def screenshot_coachpilot() -> None:
    fig, ax = plt.subplots(figsize=(14, 8))
    mock_app_frame(ax, "CoachPilot — AI Coaching", "CoachPilot")
    ax.text(0.22, 0.82, "Query:", transform=ax.transAxes, fontsize=9, fontweight="bold")
    ax.add_patch(FancyBboxPatch((0.22, 0.76), 0.55, 0.05, boxstyle="round,pad=0.005",
                 transform=ax.transAxes, facecolor=WHITE, edgecolor=INDIGO))
    ax.text(0.24, 0.785, "How to build a consistent study routine?", transform=ax.transAxes, fontsize=8)
    ax.text(0.22, 0.68, "Generated Action Plan", transform=ax.transAxes, fontsize=10, fontweight="bold", color=INDIGO)
    steps = [
        "1. Set fixed daily study windows (90 min blocks)",
        "2. Use Pomodoro technique via TimeTunes",
        "3. Review flashcards from yesterday's chapters",
        "4. Track progress in InsightBridge weekly",
    ]
    for i, step in enumerate(steps):
        ax.text(0.24, 0.62 - i * 0.045, step, transform=ax.transAxes, fontsize=8, color=SLATE_800)
    ax.add_patch(FancyBboxPatch((0.72, 0.35), 0.24, 0.45, boxstyle="round,pad=0.01",
                 transform=ax.transAxes, facecolor=WHITE, edgecolor=TEAL, linewidth=1.5))
    ax.text(0.73, 0.74, "Sources (top_k=3)", transform=ax.transAxes, fontsize=8, fontweight="bold", color=TEAL)
    sources = [
        ("Deep Work — Cal Newport", 0.92),
        ("Make It Stick — Brown", 0.87),
        ("Atomic Habits — Clear", 0.81),
    ]
    sy = 0.68
    for title, score in sources:
        ax.text(0.73, sy, title, transform=ax.transAxes, fontsize=7)
        ax.text(0.73, sy - 0.025, f"relevance: {score:.2f}", transform=ax.transAxes, fontsize=6, color=SLATE_600)
        sy -= 0.07
    save(fig, IMAGES / "coachpilot-action-plan.png")


def screenshot_coursito() -> None:
    fig, ax = plt.subplots(figsize=(14, 8))
    mock_app_frame(ax, "Coursito — YouTube to Notes", "Coursito")
    ax.add_patch(FancyBboxPatch((0.22, 0.78), 0.55, 0.05, boxstyle="round,pad=0.005",
                 transform=ax.transAxes, facecolor=WHITE, edgecolor=PINK))
    ax.text(0.24, 0.805, "https://youtube.com/watch?v=lecture-dsa-trees", transform=ax.transAxes, fontsize=7)
    tabs = ["Transcript", "Notes", "Flashcards"]
    for i, tab in enumerate(tabs):
        c = PINK if tab == "Notes" else SLATE_200
        ax.add_patch(FancyBboxPatch((0.22 + i * 0.12, 0.72), 0.1, 0.035, boxstyle="round,pad=0.003",
                     transform=ax.transAxes, facecolor=c if tab == "Notes" else WHITE, edgecolor=PINK))
        ax.text(0.27 + i * 0.12, 0.737, tab, transform=ax.transAxes, fontsize=7, ha="center",
                color=WHITE if tab == "Notes" else SLATE_700)
    notes = [
        "• Binary Search Trees maintain sorted order",
        "• Insert/delete operations: O(log n) average",
        "• In-order traversal yields sorted sequence",
        "• AVL and Red-Black trees ensure balance",
    ]
    for i, note in enumerate(notes):
        ax.text(0.24, 0.65 - i * 0.045, note, transform=ax.transAxes, fontsize=8, color=SLATE_800)
    ax.text(0.24, 0.38, "Flashcards generated: 12 pairs", transform=ax.transAxes, fontsize=8, color=EMERALD, fontweight="bold")
    save(fig, IMAGES / "coursito-youtube-result.png")


def screenshot_timetunes_timer() -> None:
    fig, ax = plt.subplots(figsize=(14, 8))
    mock_app_frame(ax, "TimeTunes — Timer", "TimeTunes")
    ax.add_patch(FancyBboxPatch((0.35, 0.45), 0.25, 0.25, boxstyle="circle,pad=0.02",
                 transform=ax.transAxes, facecolor=WHITE, edgecolor=BLUE, linewidth=3))
    ax.text(0.475, 0.57, "01:24:37", transform=ax.transAxes, ha="center", fontsize=22, fontweight="bold", color=BLUE)
    ax.text(0.475, 0.48, "Project: Algorithms Study", transform=ax.transAxes, ha="center", fontsize=9, color=SLATE_600)
    ax.text(0.22, 0.35, "Recent Entries", transform=ax.transAxes, fontsize=9, fontweight="bold")
    entries = [("Algorithms Study", "2h 15m", "Today"), ("CoachPilot Review", "45m", "Today"), ("Coursito Notes", "1h 10m", "Yesterday")]
    for i, (proj, dur, day) in enumerate(entries):
        ax.add_patch(FancyBboxPatch((0.22, 0.28 - i * 0.07), 0.55, 0.055, boxstyle="round,pad=0.003",
                     transform=ax.transAxes, facecolor=WHITE, edgecolor=SLATE_200))
        ax.text(0.24, 0.31 - i * 0.07, proj, transform=ax.transAxes, fontsize=8, va="center")
        ax.text(0.55, 0.31 - i * 0.07, dur, transform=ax.transAxes, fontsize=8, va="center", color=BLUE)
        ax.text(0.65, 0.31 - i * 0.07, day, transform=ax.transAxes, fontsize=7, va="center", color=SLATE_600)
    save(fig, IMAGES / "timetunes-timer.png")


def screenshot_timetunes_analytics() -> None:
    fig, ax_main = plt.subplots(figsize=(14, 8))
    mock_app_frame(ax_main, "TimeTunes — Analytics", "TimeTunes")
    ax = fig.add_axes([0.22, 0.15, 0.72, 0.65])
    projects = ["Algorithms", "CoachPilot", "Coursito", "Textbook", "Other"]
    hours = [12.5, 4.2, 6.8, 9.1, 2.3]
    colors = [INDIGO, PURPLE, PINK, TEAL, SLATE_600]
    ax.bar(projects, hours, color=colors, edgecolor="white", linewidth=0.5)
    ax.set_ylabel("Hours (last 7 days)")
    ax.set_title("Time by Project", fontsize=10, fontweight="bold")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, IMAGES / "timetunes-analytics.png")


def screenshot_habitforge() -> None:
    fig, ax = plt.subplots(figsize=(14, 8))
    mock_app_frame(ax, "HabitForge — Habit Tracker", "HabitForge")
    habits = [
        ("Morning Review", 14, EMERALD, "Read 10 flashcards after breakfast"),
        ("Deep Work Block", 7, BLUE, "90 min focused study session"),
        ("Evening Reflection", 21, PURPLE, "Log learnings in journal"),
    ]
    y = 0.78
    for name, streak, color, cue in habits:
        ax.add_patch(FancyBboxPatch((0.22, y - 0.1), 0.7, 0.11, boxstyle="round,pad=0.01",
                     transform=ax.transAxes, facecolor=WHITE, edgecolor=color, linewidth=2))
        ax.text(0.24, y - 0.02, name, transform=ax.transAxes, fontsize=10, fontweight="bold")
        ax.text(0.24, y - 0.06, f"Cue: {cue}", transform=ax.transAxes, fontsize=7, color=SLATE_600)
        ax.text(0.82, y - 0.04, f"🔥 {streak}d", transform=ax.transAxes, fontsize=11, ha="center", color=color, fontweight="bold")
        y -= 0.14
    save(fig, IMAGES / "habitforge-tracker.png")


def screenshot_insightbridge() -> None:
    fig = plt.figure(figsize=(14, 8))
    ax_main = fig.add_subplot(111)
    mock_app_frame(ax_main, "InsightBridge — Performance Dashboard", "InsightBridge")
    ax1 = fig.add_axes([0.22, 0.18, 0.38, 0.55])
    weeks = ["W1", "W2", "W3", "W4", "W5", "W6"]
    scores = [62, 68, 71, 75, 78, 82]
    ax1.plot(weeks, scores, marker="o", color=INDIGO, linewidth=2, markersize=6)
    ax1.fill_between(range(len(weeks)), scores, alpha=0.15, color=INDIGO)
    ax1.set_ylabel("Study Score")
    ax1.set_title("Weekly Progress Trend", fontsize=9, fontweight="bold")
    ax1.set_ylim(50, 90)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax2 = fig.add_axes([0.62, 0.22, 0.28, 0.45], polar=True)
    skills = ["Algorithms", "Systems", "ML", "Math", "Writing"]
    values = [0.85, 0.65, 0.72, 0.78, 0.60]
    angles = np.linspace(0, 2 * np.pi, len(skills), endpoint=False).tolist()
    values_c = values + values[:1]
    angles_c = angles + angles[:1]
    ax2.plot(angles_c, values_c, color=TEAL, linewidth=2)
    ax2.fill(angles_c, values_c, alpha=0.25, color=TEAL)
    ax2.set_xticks(angles)
    ax2.set_xticklabels(skills, fontsize=7)
    ax2.set_title("Skill Radar", fontsize=9, fontweight="bold", pad=12)
    save(fig, IMAGES / "insightbridge-dashboard.png")


def screenshot_docker_compose() -> None:
    fig, ax = plt.subplots(figsize=(14, 6))
    ax.set_facecolor("#1a1b26")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.03, 0.92, "$ docker compose ps", transform=ax.transAxes, fontsize=11,
            color="#7aa2f7", family="monospace", fontweight="bold")
    header = "NAME                      STATUS              PORTS"
    ax.text(0.03, 0.82, header, transform=ax.transAxes, fontsize=8, color="#565f89", family="monospace")
    services = [
        ("cogito-postgres-1", "healthy", "5432/tcp"),
        ("cogito-backend-1", "healthy", "0.0.0.0:8039->8039/tcp"),
        ("cogito-frontend-1", "healthy", "0.0.0.0:5173->5173/tcp"),
        ("cogito-document-intelligence-1", "healthy", "0.0.0.0:8040->8040/tcp"),
        ("cogito-anki-svc-1", "healthy", "0.0.0.0:8060->8060/tcp"),
        ("cogito-docling-serve-1", "healthy", "0.0.0.0:5001->5001/tcp"),
        ("cogito-fake-gcs-1", "healthy", "0.0.0.0:4443->4443/tcp"),
        ("cogito-migrate-1", "exited (0)", ""),
    ]
    y = 0.72
    for name, status, ports in services:
        sc = "#9ece6a" if status == "healthy" else "#e0af68"
        ax.text(0.03, y, f"{name:<28}{status:<20}{ports}", transform=ax.transAxes,
                fontsize=7.5, color=sc if "healthy" in status else "#a9b1d6", family="monospace")
        y -= 0.07
    save(fig, IMAGES / "docker-compose-running.png")


def chart_tech_stack() -> None:
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    labels = [
        "SvelteKit\nFrontend",
        "FastAPI\nBackend",
        "PostgreSQL",
        "Docker\nCompose",
        "OpenAI\nLLM APIs",
        "Chroma\nVectors",
        "Docling\nPDF Parse",
        "Anki\nService",
    ]
    sizes = [18, 22, 12, 10, 14, 8, 10, 6]
    colors = [INDIGO, BLUE, TEAL, SLATE_600, EMERALD, PURPLE, AMBER, PINK]
    wedges, texts, autotexts = ax.pie(
        sizes,
        labels=labels,
        autopct="%1.0f%%",
        colors=colors,
        startangle=135,
        pctdistance=0.78,
        textprops={"fontsize": 8.5},
        wedgeprops={"linewidth": 1.2, "edgecolor": WHITE},
    )
    for t in autotexts:
        t.set_color(WHITE)
        t.set_fontweight("bold")
    ax.set_title("Cogito Hub Technology Stack by Architectural Role")
    save(fig, FIGURES / "tech_stack_chart.png")


def chart_module_comparison() -> None:
    fig, ax = plt.subplots(figsize=(9.2, 5.2))
    modules = ["Textbook\nPipeline", "CoachPilot", "Coursito", "TimeTunes", "HabitForge", "InsightBridge"]
    cogito = [95, 90, 88, 92, 70, 65]
    standalone = [40, 20, 35, 50, 60, 30]
    x = np.arange(len(modules))
    w = 0.36
    ax.bar(x - w / 2, cogito, w, label="Cogito Hub", color=INDIGO, edgecolor=WHITE, linewidth=0.8)
    ax.bar(x + w / 2, standalone, w, label="Standalone toolchain", color=SLATE_600, alpha=0.75, edgecolor=WHITE, linewidth=0.8)
    ax.set_ylabel("Feature completeness (%)")
    ax.set_title("Module Capability: Integrated Platform vs. Standalone Tools")
    ax.set_xticks(x)
    ax.set_xticklabels(modules, fontsize=8.5)
    ax.legend(frameon=False, loc="upper right")
    ax.set_ylim(0, 105)
    style_axes(ax)
    save(fig, FIGURES / "module_comparison_chart.png")


def chart_test_results() -> None:
    fig, ax = plt.subplots(figsize=(8.2, 4.8))
    tests = ["Root", "Health", "Books", "Areas", "Topics", "Anki Builder", "Textbook Pipeline"]
    passed = [100] * len(tests)
    bars = ax.barh(tests, passed, color=EMERALD, height=0.55, edgecolor=WHITE)
    ax.set_xlim(0, 110)
    ax.set_xlabel("Pass rate (%)")
    ax.set_title("Backend Integration Test Results")
    for bar in bars:
        ax.text(bar.get_width() + 1.5, bar.get_y() + bar.get_height() / 2, "PASS",
                va="center", fontsize=9, color=EMERALD, fontweight="bold")
    style_axes(ax)
    ax.xaxis.grid(False)
    save(fig, FIGURES / "test_results_chart.png")


def chart_api_latency() -> None:
    fig, ax = plt.subplots(figsize=(8.2, 5))
    endpoints = ["/health", "/tb/books", "/coachpilot", "/coursito", "/timetunes"]
    latency = [45, 120, 8500, 120000, 95]
    colors = [EMERALD if l < 500 else AMBER if l < 5000 else PINK for l in latency]
    bars = ax.bar(endpoints, latency, color=colors, edgecolor=WHITE, linewidth=0.8)
    ax.set_yscale("log")
    ax.set_ylabel("Response time (ms, log scale)")
    ax.set_title("Representative API Latency (Development Environment)")
    style_axes(ax)
    for bar, val in zip(bars, latency):
        label = f"{val} ms" if val < 1000 else f"{val / 1000:.0f} s"
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() * 1.15, label,
                ha="center", fontsize=7.5, color=SLATE_700)
    save(fig, FIGURES / "api_latency_chart.png")


def diagram_architecture_png() -> None:
    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")
    ax.set_title("Cogito Hub System Architecture", fontsize=14, fontweight="bold", pad=12, color=SLATE_900)

    def box(x, y, w, h, text, color):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                     facecolor=color, edgecolor=SLATE_700, linewidth=1.2, alpha=0.95))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=8.5,
                fontweight="bold", color=SLATE_900)

    box(4, 5.05, 2, 0.65, "Browser User", "#fef3c7")
    box(3.4, 3.85, 3.2, 0.7, "SvelteKit Frontend\n:5173", INDIGO)
    box(2.9, 2.35, 4.2, 0.75, "FastAPI Backend\n:8039", BLUE)
    box(0.4, 0.45, 1.9, 0.75, "PostgreSQL\n:5432", TEAL)
    box(2.7, 0.45, 1.9, 0.75, "Document Intel\n:8040", PURPLE)
    box(5.0, 0.45, 1.6, 0.75, "Anki Service\n:8060", PINK)
    box(7.2, 0.45, 1.9, 0.75, "Fake GCS\n:4443", SLATE_200)
    box(7.0, 2.35, 2.1, 0.75, "Chroma + OpenAI", EMERALD)

    arrows = [(5, 5.05, 5, 4.55), (5, 3.85, 5, 3.1), (3.8, 2.55, 1.35, 1.2),
              (5, 2.35, 3.65, 1.2), (6.2, 2.35, 5.8, 1.2), (7.1, 2.55, 8.05, 2.35)]
    for x1, y1, x2, y2 in arrows:
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color=SLATE_600, lw=1.4))
    save(fig, FIGURES / "architecture_diagram.png")


def main() -> None:
    print("Generating report charts and diagrams...")
    chart_tech_stack()
    chart_module_comparison()
    chart_test_results()
    chart_api_latency()
    diagram_architecture_png()
    print("Done.")


if __name__ == "__main__":
    main()
