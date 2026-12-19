"""Export Catppuccin Frappé PNG summary figures for GitHub README & REPORT.md."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt

SCRIPT_DIR = Path(__file__).resolve().parent
REPORT_DIR = SCRIPT_DIR.parent / "report"
ASSETS_DIR = REPORT_DIR / "assets"

# Catppuccin Frappé palette
BASE = "#303446"
MANTLE = "#292c3c"
SURFACE0 = "#414559"
SURFACE1 = "#51576d"
TEXT = "#c6d0f5"
SUBTEXT0 = "#a5adce"
BLUE = "#8caaee"
PEACH = "#ef9f76"
GREEN = "#a6d189"
RED = "#e78284"
YELLOW = "#e5c890"


def configure_korean_font() -> None:
    font_path = Path("/System/Library/Fonts/Supplemental/AppleGothic.ttf")
    if font_path.exists():
        fm.fontManager.addfont(str(font_path))
        prop = fm.FontProperties(fname=str(font_path))
        plt.rcParams["font.family"] = prop.get_name()
    else:
        plt.rcParams["font.family"] = "AppleGothic"
    plt.rcParams["axes.unicode_minus"] = False


def style_axes(ax: plt.Axes) -> None:
    ax.set_facecolor(MANTLE)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(SURFACE1)
        ax.spines[spine].set_linewidth(0.9)
    ax.tick_params(colors=SUBTEXT0, labelsize=9.5)
    ax.grid(color=SURFACE0, linewidth=0.7, alpha=0.8)
    ax.set_axisbelow(True)


def build_alignment_png() -> Path:
    p1 = json.loads((REPORT_DIR / "part1_alignment_payload.json").read_text(encoding="utf-8"))
    lots = [r for r in p1["lots"] if r["sh_q1_span"] is not None]

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(12.2, 4.9), gridspec_kw={"width_ratios": [1.65, 1.0]}
    )
    fig.patch.set_facecolor(BASE)

    # Left: 136-lot scatter (-80m Q1 span vs PPM)
    style_axes(ax1)
    ax1.axvspan(25.0, 36.0, color=RED, alpha=0.08, zorder=0)
    ax1.axvline(25.0, color=BLUE, linestyle="--", linewidth=1.4, zorder=1)
    ax1.text(25.35, 3280, "25°C 기준선\n(정상 25.8% 초과)", color=SUBTEXT0, fontsize=8.3, va="top", linespacing=1.25)

    norm = [r for r in lots if r["group"] == 0]
    sing = [r for r in lots if r["group"] == 2]
    clust = [r for r in lots if r["group"] == 1]

    ax1.scatter([r["sh_q1_span"] for r in norm], [r["ppm"] for r in norm], s=32, color=BLUE, alpha=0.50, edgecolors="none", label="정상 로트 (124개 유효)", zorder=2)
    ax1.scatter([r["sh_q1_span"] for r in sing], [r["ppm"] for r in sing], s=68, color=YELLOW, edgecolors=MANTLE, linewidth=1.2, label="단발 이상 3개 (#22·58·101)", zorder=3)
    ax1.scatter([r["sh_q1_span"] for r in clust], [r["ppm"] for r in clust], s=76, color=RED, edgecolors=MANTLE, linewidth=1.2, label="연속 대형 사고 5개 (25.1~28.0°C)", zorder=4)

    offsets = {
        64: (7, 4, "left", "center"),
        65: (7, 5, "left", "bottom"),
        109: (-8, 4, "right", "center"),
        110: (7, -6, "left", "top"),
        108: (-8, 5, "right", "bottom"),
        22: (-7, 4, "right", "bottom"),
        58: (-7, 5, "right", "bottom"),
        101: (-7, -6, "right", "top"),
    }
    for r in sing + clust:
        dx, dy, ha, va = offsets.get(r["batch_idx"], (6, 4, "left", "bottom"))
        col = RED if r["group"] == 1 else YELLOW
        ax1.annotate(
            f"#{r['batch_idx']}",
            (r["sh_q1_span"], r["ppm"]),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=8.5,
            fontweight="bold",
            color=col,
            ha=ha,
            va=va,
        )

    ax1.set_xlim(6.5, 36.0)
    ax1.set_ylim(-120, 4050)
    ax1.set_xlabel("-80분 정렬 소입 1존 온도폭 (P99 - P01, °C)", color=TEXT, fontsize=10, labelpad=8)
    ax1.set_ylabel("배치 불량률 (PPM)", color=TEXT, fontsize=10, labelpad=8)
    ax1.set_title("1) 136개 로트: 소입 1존 온도폭 vs 불량률(PPM)", color=TEXT, fontsize=11.5, fontweight="bold", pad=12, loc="left")
    leg = ax1.legend(loc="upper left", frameon=True, facecolor=BASE, edgecolor=SURFACE1, fontsize=8.3)
    for t in leg.get_texts():
        t.set_color(TEXT)

    # Right: Regime comparison bar chart
    style_axes(ax2)
    regimes = p1["regimes"]
    labels = [r["regime"].replace(" (", "\n(") for r in regimes]
    vals = [r["low_pct_med"] for r in regimes]
    bar_cols = [GREEN, PEACH, BLUE]
    bars = ax2.bar(labels, vals, color=bar_cols, width=0.56, alpha=0.88, edgecolor=MANTLE, linewidth=1.0, zorder=3)
    ax2.grid(axis="x", visible=False)
    for bar, r in zip(bars, regimes):
        h = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width() / 2, h + 0.25, f"{h:.1f}%\n({r['ev_hr_med']:.2f}회/h)", ha="center", va="bottom", color=TEXT, fontsize=9, fontweight="bold")
    ax2.set_ylim(0, 9.8)
    ax2.set_ylabel("OP < 20% 시간 비중 중앙값 (%)", color=TEXT, fontsize=10, labelpad=8)
    ax2.set_title("2) 시기별 '빈 컨베이어' 비중 (Regime Shift)", color=TEXT, fontsize=11.5, fontweight="bold", pad=12, loc="left")

    fig.suptitle(
        "Episode 3 · -80분 시간 정렬 및 136개 로트 빈 컨베이어 검증 (CCF +77분 r=+0.723)",
        color=TEXT,
        fontsize=13,
        fontweight="bold",
        y=0.98,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    out = ASSETS_DIR / "01_alignment_136lots.png"
    fig.savefig(out, dpi=160, facecolor=BASE)
    plt.close(fig)
    return out


def build_tradeoff_png() -> Path:
    p2 = json.loads((REPORT_DIR / "part2_backtest_payload.json").read_text(encoding="utf-8"))
    rules = p2["rules"]

    fig, ax = plt.subplots(figsize=(10.4, 5.4))
    fig.patch.set_facecolor(BASE)
    style_axes(ax)

    # Target zone (X: 0~15%, Y: 80~100%)
    rect = mpatches.Rectangle((0, 80), 15, 20, facecolor=GREEN, alpha=0.14, edgecolor=GREEN, linestyle="--", linewidth=1.6, zorder=1)
    ax.add_patch(rect)
    ax.text(0.8, 102.2, "현장 목표 구역 (0개 진입)", color=GREEN, fontsize=9.8, fontweight="bold", va="bottom")

    rules_a = [r for r in rules if r["group"] == "A"]
    rules_b = [r for r in rules if r["group"] == "B"]
    ax.scatter(
        [r["far_pct"] + (0.7 if r["id"] == "A3" else 0.0) for r in rules_a],
        [r["c_pct"] for r in rules_a],
        s=95, color=PEACH, edgecolors=MANTLE, linewidth=1.4, label="Test A · 1~2월 기준 → 3~7월 (103~104 정상)", zorder=4,
    )
    ax.scatter(
        [r["far_pct"] for r in rules_b],
        [r["c_pct"] for r in rules_b],
        s=95, color=BLUE, edgecolors=MANTLE, linewidth=1.4, label="Test B · 3월 재기준화 → 4~7월 (82~83 정상)", zorder=4,
    )

    label_cfg = {
        "A1": ("소입2존·건조2존 ±3σ\n(99.0%, 일 3.0~3.2건)", -2, -16, "right", "top"),
        "A2": ("소입1존 ±3σ", 0, 12, "center", "bottom"),
        "A4": ("소입2존 ±4σ 2연속\n(39.8%, 일 1.03건)", -6, -15, "center", "top"),
        "A5": ("소입1존 비모수", 0, 12, "center", "bottom"),
        "A6": ("1분 CP ±0.015\n(49.0%, 일 1.11건)", 4, -15, "left", "top"),
        "A7": ("복합 Q1±3σ&CP±4σ", -10, 0, "right", "center"),
        "B1": ("3월 소입2존 ±3σ", 0, 12, "center", "bottom"),
        "B4": ("소입1존 3월 비모수", 9, 2, "left", "center"),
        "B5": ("2h롤링 P95 (27.8°C)", 9, 6, "left", "bottom"),
        "B6": ("3월 CP 비모수\n(4/18 92~222분 전)", 0, -14, "center", "top"),
        "B2": ("3월 2연속 (0/5)", 9, 10, "left", "bottom"),
        "B3": ("3월 소입2존 비모수\n(0/5)", 0, 14, "center", "bottom"),
    }
    for r in rules:
        if r["id"] not in label_cfg:
            continue
        txt, dx, dy, ha, va = label_cfg[r["id"]]
        ax.annotate(
            txt,
            (r["far_pct"], r["c_pct"]),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=8.3,
            color=TEXT,
            ha=ha,
            va=va,
            linespacing=1.25,
        )

    ax.set_xlim(-3, 106)
    ax.set_ylim(-12, 115)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.set_yticks([0, 20, 40, 60, 80, 100])
    ax.set_xticklabels([f"{v}%" for v in [0, 20, 40, 60, 80, 100]])
    ax.set_yticklabels([f"{v}%" for v in [0, 20, 40, 60, 80, 100]])
    ax.set_xlabel("정상 로트 오경보율 (낮을수록 우수 → 왼쪽)", color=TEXT, fontsize=10.5, labelpad=8)
    ax.set_ylabel("연속 대형 사고 5개 포착률", color=TEXT, fontsize=10.5, labelpad=8)
    ax.set_title(
        "Episode 3 · Phase I → Phase II 실시간 관리도 13개 규칙 성적표 (사후 끼워맞추기 없음)",
        color=TEXT, fontsize=12.5, fontweight="bold", pad=16, loc="left",
    )
    leg = ax.legend(loc="lower right", frameon=True, facecolor=BASE, edgecolor=SURFACE1, fontsize=8.8)
    for t in leg.get_texts():
        t.set_color(TEXT)

    # Compact explanatory note
    ax.text(
        0.01, -0.17,
        "※ 1편의 점당 오경보 4%가 6시간 로트(5분 점 72개)에서 1 - 0.96^72 = 94.7%로 누적되고 3~6월 Regime Shift가 겹쳐 1~2월 ±3σ가 97~99%로 폭발함.",
        transform=ax.transAxes,
        color=SUBTEXT0,
        fontsize=8.3,
    )

    plt.tight_layout(rect=[0, 0.04, 1, 1])
    out = ASSETS_DIR / "02_phase1_phase2_tradeoff.png"
    fig.savefig(out, dpi=160, facecolor=BASE)
    plt.close(fig)
    return out


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    configure_korean_font()
    p1 = build_alignment_png()
    p2 = build_tradeoff_png()
    print(f"Saved {p1} ({p1.stat().st_size:,} bytes)")
    print(f"Saved {p2} ({p2.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
