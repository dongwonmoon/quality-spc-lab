"""Episode 3 Part 3: Build standalone Catppuccin Frappé HTML charts via shared/chart_builder.py."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from shared.chart_builder import render_chart_html  # noqa: E402

REPORT_DIR = Path(__file__).resolve().parents[1] / "report"


def build_part1_chart() -> None:
    p1 = json.loads((REPORT_DIR / "part1_alignment_payload.json").read_text(encoding="utf-8"))
    pts = []
    for r in p1["lots"]:
        if r["sh_q1_span"] is None:
            continue
        col = "red" if r["group"] == 1 else ("yellow" if r["group"] == 2 else "blue")
        rad = 6.5 if r["group"] > 0 else 4.0
        pts.append({
            "x": r["sh_q1_span"],
            "y": r["ppm"],
            "color": col,
            "r": rad,
            "label": f"#{r['batch_idx']} ({r['mmdd']})",
        })

    regimes = p1["regimes"]
    spec = {
        "title": "Episode 3 (1/2) · -80분 시간 정렬 및 136개 로트 빈 컨베이어 검증",
        "subtitle": "소입로(0분) → 건조로(+76~80분) 시차 복원 후 136개 로트 온도폭 vs 불량률(PPM) 및 시기별 OP 급락 비중",
        "kpis": [
            {"label": "7개월 CCF 피크 (lag=+76분)", "value": f"r = {p1['ccf_7m']['76']:+.2f}", "sub": f"lag=0분은 r={p1['ccf_7m']['0']:+.2f}", "color": "peach"},
            {"label": "빈 컨베이어 발생 로트", "value": "93.4%", "sub": "예외가 아닌 일상 현상 (OP<20%, 3분↑)", "color": "blue"},
            {"label": "3~6월 소입1존폭 ↔ PPM", "value": "+0.07 → +0.25", "sub": "-80분 정렬 시 유의 복원 (p=0.015)", "color": "green"},
            {"label": "이상 8개 분화 (25°C 기준)", "value": "연속 5/5 · 단발 0/3", "sub": "단, 정상 로트 25.8%도 25°C 이상", "color": "red"},
        ],
        "charts": [
            {
                "type": "scatter",
                "title": "1) 136개 로트: -80분 정렬 소입 1존 온도폭(P99−P01) vs 불량률(PPM)",
                "subtitle": "빨강=연속 대형 사고 5개(#64·65·108~110) · 노랑=단발 이상 3개(#22·58·101) · 파랑=정상 로트",
                "xLabel": "소입1존 온도폭(°C)",
                "yLabel": "불량률(PPM)",
                "xRange": [6, 36],
                "yRange": [0, 4000],
                "xDec": 0,
                "yDec": 0,
                "height": 300,
                "legend": [
                    {"label": "연속 대형 사고 5개 (25.1~28.0°C)", "color": "red"},
                    {"label": "단발 이상 3개 (19.4~23.1°C)", "color": "yellow"},
                    {"label": "정상 로트", "color": "blue"},
                ],
                "points": pts,
                "note": "연속 대형 사고 5개는 모두 25°C 이상에 몰렸으나 정상 로트 32/124(25.8%)도 25°C 이상이라 단독 로트 차단 기준으로는 비용이 과다합니다.",
            },
            {
                "type": "bar",
                "title": "2) 시기별 '빈 컨베이어(OP < 20%)' 시간 비중 중앙값 (%)",
                "subtitle": "3~6월 조업 구간 이동(Regime Shift)의 실체 — 투입 끊김 비중이 1.8배 증가했다가 7월 복귀",
                "x": [r["regime"] for r in regimes],
                "y": [r["low_pct_med"] for r in regimes],
                "colors": ["green", "peach", "blue"],
                "yDec": 1,
                "yUnit": "%",
                "height": 240,
                "note": "1~2월(4.1%) → 3~6월(7.2%) → 7월(4.4%). 현장 보전·작업 일지가 없으므로 실제 원인(공급기 노후화 vs 품종 교체 빈도)은 현장 확인이 필요합니다.",
            },
        ],
    }
    out = render_chart_html(spec, REPORT_DIR / "01_alignment_and_136lots.html")
    print(f"Built {out} ({out.stat().st_size:,} bytes)")


def build_part2_chart() -> None:
    p2 = json.loads((REPORT_DIR / "part2_backtest_payload.json").read_text(encoding="utf-8"))
    rules = p2["rules"]
    pts = [
        {
            "x": r["far_pct"],
            "y": r["c_pct"],
            "color": "peach" if r["group"] == "A" else "blue",
            "r": 6.5,
            "label": f"[{r['group']}] {r['short']} ({r['per_day']:.2f}건/일)",
        }
        for r in rules
    ]

    pick_ids = ["A1", "A4", "A6", "B1", "B2", "B3", "B5", "B6"]
    picked = [r for r in rules if r["id"] in pick_ids]

    spec = {
        "title": "Episode 3 (2/2) · Phase I → Phase II 실시간 관리도 13개 규칙 성적표",
        "subtitle": "사후 끼워맞추기 없이 1~2월(Test A)·3월(Test B) 기준을 고정해 미래 구간에 스트리밍 적용한 결과",
        "kpis": [
            {"label": "1~2월 ±3σ 그대로 적용 시", "value": "97~99%", "sub": "정상 로트 오경보 · 하루 3.0건", "color": "red"},
            {"label": "확률 누적 함정 (72점 로트)", "value": f"{p2['prob_accum_72_pct']:.1f}%", "sub": "점당 4%여도 1 − 0.96^72 폭등", "color": "yellow"},
            {"label": "3월 재기준화 + 오경보 억제", "value": "사고 0~2/5", "sub": "오경보 10~28%로 줄이면 미탐 급증", "color": "peach"},
            {"label": "4/18 유일 조기 포착 단서", "value": "92~222분 전", "sub": "1분 CP 3월 비모수 (6/13~15 미탐)", "color": "blue"},
        ],
        "charts": [
            {
                "type": "scatter",
                "title": "1) 탐지율 vs 오경보율 트레이드오프 (13개 규칙 전체)",
                "subtitle": "왼쪽 위(오경보 15% 이하 & 사고 포착 80% 이상) 목표 구역에 들어간 규칙은 0개",
                "xLabel": "정상 로트 오경보율(%)",
                "yLabel": "연속사고 5개 포착률(%)",
                "xRange": [0, 105],
                "yRange": [-6, 108],
                "xDec": 0,
                "yDec": 0,
                "height": 300,
                "legend": [
                    {"label": "Test A · 1~2월 기준 → 3~7월", "color": "peach"},
                    {"label": "Test B · 3월 재기준화 → 4~7월", "color": "blue"},
                ],
                "points": pts,
                "note": "출구 건조2존 ±3σ(0m)도 오경보 99.0%였으며 #64 포착 시점이 +15m로 소입로(-80m, +90m)보다 75분 늦었습니다.",
            },
            {
                "type": "bar",
                "title": "2) 주요 규칙별 일평균 경보 이벤트 수 (30분 내 연속 경보 병합 기준)",
                "subtitle": "단독 로트 차단용이 아닌 저비용 점검·추세 감시용으로 전환해야 현장 수용성이 확보됩니다",
                "x": [r["short"] for r in picked],
                "y": [r["per_day"] for r in picked],
                "colors": ["peach" if r["group"] == "A" else "blue" for r in picked],
                "yDec": 2,
                "yUnit": "건",
                "height": 250,
                "note": "반면 배치 종료 시 출구 불량률에 적용한 Laney p' 관리도(1편)는 7개월(136로트) 중 8회(월 약 1회)만 울려 오경보 피로가 매우 낮았습니다.",
            },
        ],
    }
    out = render_chart_html(spec, REPORT_DIR / "02_phase1_phase2_tradeoff.html")
    print(f"Built {out} ({out.stat().st_size:,} bytes)")


def main() -> None:
    build_part1_chart()
    build_part2_chart()


if __name__ == "__main__":
    main()
