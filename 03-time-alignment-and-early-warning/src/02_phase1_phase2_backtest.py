"""Episode 3 Part 2: Leak-free Phase I -> Phase II real-time control chart backtest (13 rules)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "01-heat-treatment-spc" / "data" / "raw"
REPORT_DIR = Path(__file__).resolve().parents[1] / "report"
OUT_JSON = REPORT_DIR / "part2_backtest_payload.json"

CLUSTER_IDS = {64, 65, 108, 109, 110}
SINGLE_IDS = {58, 101}


def mr_limits(s: pd.Series) -> dict[str, float]:
    sv = s.dropna()
    dt = sv.index.to_series().diff().dt.total_seconds()
    sig = float(sv.diff().abs()[dt == 300].mean() / 1.128)
    mu = float(sv.mean())
    return {"mu": mu, "sig": sig}


def consec_2(al_series: pd.Series, step_sec: int = 300) -> pd.Series:
    al = al_series.fillna(False).astype(bool)
    dt_ok = al.index.to_series().diff().dt.total_seconds() == step_sec
    return (al & al.shift(1, fill_value=False) & dt_ok).fillna(False)


def main() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    qdf = pd.read_excel(RAW_DIR / "열처리_품질데이터.xlsx").copy()
    qdf["작업일_dt"] = pd.to_datetime(qdf["작업일"])
    qdf = qdf.sort_values(["작업일_dt", "배정번호"]).reset_index(drop=True)
    qdf["batch_idx"] = np.arange(1, len(qdf) + 1)
    qdf["p"] = qdf["불량수량"] / qdf["총수량"]
    qdf["ppm"] = qdf["p"] * 1e6

    p_bar = qdf["불량수량"].sum() / qdf["총수량"].sum()
    se_i = np.sqrt(p_bar * (1 - p_bar) / qdf["총수량"])
    z_i = (qdf["p"] - p_bar) / se_i
    sigma_z = np.abs(np.diff(z_i)).mean() / 1.128
    qdf["laney_ooc"] = qdf["ppm"] > (p_bar + 3 * se_i * sigma_z) * 1e6

    raw = pd.read_csv(RAW_DIR / "data.csv", encoding="cp949")
    raw["ts"] = pd.to_datetime(raw["TAG_MIN"])
    raw = raw.sort_values("ts").reset_index(drop=True)
    bounds = raw.groupby("배정번호")["ts"].agg(["min", "max"]).reindex(qdf["배정번호"])

    cols = ["소입로 온도 1 Zone", "소입로 온도 2 Zone", "소입1존 OP", "소입로 CP 값", "건조로 온도 2 Zone"]
    df1 = raw.set_index("ts")[cols].resample("1min").mean().dropna(how="all")
    df5 = raw.set_index("ts")[cols].resample("5min").first().dropna(how="all")

    def eval_rule(rule_id: str, group: str, name: str, short: str, triggered: pd.Series, test_df: pd.DataFrame, shift_min: int = 80, merge_min: int = 30) -> dict:
        triggered = triggered.fillna(False).astype(bool)
        test_lots = set(test_df["배정번호"])
        days = int(raw.loc[raw["배정번호"].isin(test_lots), "ts"].dt.date.nunique())
        t_start = bounds.loc[test_df["배정번호"].iloc[0], "min"] - pd.Timedelta(minutes=shift_min)
        t_end = bounds.loc[test_df["배정번호"].iloc[-1], "max"]

        al_t = triggered.loc[t_start:t_end]
        al_t = al_t[al_t].index
        events, last = 0, None
        for t in al_t:
            if last is None or (t - last).total_seconds() > merge_min * 60:
                events += 1
            last = t

        c_hit, s_hit, n_hit, n_tot = 0, 0, 0, 0
        lead_parts = []
        for _, r in test_df.iterrows():
            b, lot = int(r["batch_idx"]), int(r["배정번호"])
            t0, t1 = bounds.loc[lot, "min"], bounds.loc[lot, "max"]
            sub = triggered.loc[t0 - pd.Timedelta(minutes=shift_min) : t1 - pd.Timedelta(minutes=shift_min)]
            if len(sub) == 0:
                continue
            hit = bool(sub.any())
            if b in CLUSTER_IDS:
                if hit:
                    c_hit += 1
                    lead_m = int(round((t1 - sub[sub].index[0]).total_seconds() / 60.0))
                    lead_parts.append(f"#{b}(+{lead_m}m)")
                else:
                    lead_parts.append(f"#{b}(미탐)")
            elif b in SINGLE_IDS:
                if hit:
                    s_hit += 1
            else:
                n_tot += 1
                if hit:
                    n_hit += 1

        rec = {
            "id": rule_id,
            "group": group,
            "name": name,
            "short": short,
            "c_hit": int(c_hit),
            "c_pct": round(c_hit / 5.0 * 100, 1),
            "s_hit": int(s_hit),
            "n_hit": int(n_hit),
            "n_tot": int(n_tot),
            "far_pct": round(n_hit / n_tot * 100, 1) if n_tot else 0.0,
            "per_day": round(events / days, 2) if days else 0.0,
            "events": int(events),
            "days": days,
            "leads": " ".join(lead_parts),
        }
        print(
            f"[{group}] {name:34s} | 사고:{c_hit}/5 | 단발:{s_hit}/2 | "
            f"오경보:{n_hit:3d}/{n_tot} ({rec['far_pct']:5.1f}%) | "
            f"{rec['per_day']:4.2f}/일 ({events:3d}건) | {rec['leads']}"
        )
        return rec

    # Test A: Phase I = Jan-Feb normal 24 lots (#1..25 excl #22) -> Test Mar-Jul (#26..136)
    p1_lots = set(qdf[(qdf["batch_idx"] <= 25) & (~qdf["laney_ooc"])]["배정번호"])
    p1_5m = raw.loc[raw["배정번호"].isin(p1_lots)].set_index("ts")[cols].resample("5min").first().dropna(how="all")
    p2_a = qdf[qdf["batch_idx"] >= 26].copy()

    limA_q1 = mr_limits(p1_5m["소입로 온도 1 Zone"])
    limA_q2 = mr_limits(p1_5m["소입로 온도 2 Zone"])
    limA_cp = mr_limits(p1_5m["소입로 CP 값"])
    limA_d2 = mr_limits(p1_5m["건조로 온도 2 Zone"])
    q1_p1_lo, q1_p1_hi = p1_5m["소입로 온도 1 Zone"].dropna().quantile([0.00135, 0.99865])

    cp_1m = df1["소입로 CP 값"]
    q1_al3 = (df5["소입로 온도 1 Zone"] - limA_q1["mu"]).abs() > 3 * limA_q1["sig"]
    cp_al4 = (df5["소입로 CP 값"] - limA_cp["mu"]).abs() > 4 * limA_cp["sig"]
    combo_q1_cp4 = q1_al3.rolling(3, min_periods=1).max().astype(bool) & cp_al4.rolling(3, min_periods=1).max().astype(bool)

    # Test B: Phase I Recalibration = March normal 20 lots (#26..45) -> Test Apr-Jul (#46..136)
    mar_lots = set(qdf[(qdf["batch_idx"] >= 26) & (qdf["batch_idx"] <= 45)]["배정번호"])
    mar_5m = raw.loc[raw["배정번호"].isin(mar_lots)].set_index("ts")[cols].resample("5min").first().dropna(how="all")
    mar_1m = raw.loc[raw["배정번호"].isin(mar_lots)].set_index("ts")[cols].resample("1min").mean().dropna(how="all")
    p2_b = qdf[qdf["batch_idx"] >= 46].copy()

    limB_q2 = mr_limits(mar_5m["소입로 온도 2 Zone"])
    q2_m_lo, q2_m_hi = mar_5m["소입로 온도 2 Zone"].dropna().quantile([0.00135, 0.99865])
    q1_m_lo, q1_m_hi = mar_5m["소입로 온도 1 Zone"].dropna().quantile([0.00135, 0.99865])

    q1_roll_span = df1["소입로 온도 1 Zone"].rolling("120min", min_periods=60).apply(
        lambda x: np.percentile(x, 99) - np.percentile(x, 1), raw=True
    )
    mar_span_95 = float(q1_roll_span.loc[mar_1m.index].dropna().quantile(0.95))

    cp_m = mar_1m["소입로 CP 값"].dropna()
    cp_m = cp_m[cp_m > 0.35]
    cp_m_lo, cp_m_hi = float(cp_m.quantile(0.00135)), float(cp_m.quantile(0.99865))

    print("=== Phase I -> Phase II 기준선 ===")
    print(f"  Test A (1~2월) Q1 ±3σ=[{limA_q1['mu']-3*limA_q1['sig']:.2f}, {limA_q1['mu']+3*limA_q1['sig']:.2f}] | Q2 ±3σ=[{limA_q2['mu']-3*limA_q2['sig']:.2f}, {limA_q2['mu']+3*limA_q2['sig']:.2f}]")
    print(f"  Test A (1~2월) Q1 비모수=[{q1_p1_lo:.2f}, {q1_p1_hi:.2f}] | D2 ±3σ=[{limA_d2['mu']-3*limA_d2['sig']:.2f}, {limA_d2['mu']+3*limA_d2['sig']:.2f}]")
    print(f"  Test B (3월)   Q2 ±3σ=[{limB_q2['mu']-3*limB_q2['sig']:.2f}, {limB_q2['mu']+3*limB_q2['sig']:.2f}] | Q2 비모수=[{q2_m_lo:.2f}, {q2_m_hi:.2f}] | Q1 비모수=[{q1_m_lo:.2f}, {q1_m_hi:.2f}]")
    print(f"  Test B (3월)   2h롤링 Q1 P95={mar_span_95:.1f}°C | 1분 CP 비모수=[{cp_m_lo:.4f}, {cp_m_hi:.4f}]")
    print(f"  확률 누적 확인: 1 - (1 - 0.04)^72 = {(1 - 0.96**72)*100:.1f}%\n")

    print("=== 13개 관리도 규칙 실전 성적표 ===")
    rules = [
        eval_rule("A1", "A", "소입2존 ±3σ (1점, -80m)", "소입2존 ±3σ", (df5["소입로 온도 2 Zone"] - limA_q2["mu"]).abs() > 3 * limA_q2["sig"], p2_a, 80),
        eval_rule("A2", "A", "소입1존 ±3σ (1점, -80m)", "소입1존 ±3σ", q1_al3, p2_a, 80),
        eval_rule("A3", "A", "건조2존 ±3σ (1점, 출구0m)", "건조2존 ±3σ(출구)", (df5["건조로 온도 2 Zone"] - limA_d2["mu"]).abs() > 3 * limA_d2["sig"], p2_a, 0),
        eval_rule("A4", "A", "소입2존 ±4σ (2점연속, -80m)", "소입2존 ±4σ 2연속", consec_2((df5["소입로 온도 2 Zone"] - limA_q2["mu"]).abs() > 4 * limA_q2["sig"]), p2_a, 80),
        eval_rule("A5", "A", "소입1존 비모수 (P0.1~99.9)", "소입1존 비모수", (df5["소입로 온도 1 Zone"] < q1_p1_lo) | (df5["소입로 온도 1 Zone"] > q1_p1_hi), p2_a, 80),
        eval_rule("A6", "A", "1분 CP 0.450±0.015 (-80m)", "1분 CP ±0.015", (cp_1m > 0.35) & ((cp_1m - 0.45).abs() > 0.015), p2_a, 80),
        eval_rule("A7", "A", "복합: 소입1존±3σ & CP±4σ", "복합 Q1±3σ&CP±4σ", combo_q1_cp4, p2_a, 80),
        eval_rule("B1", "B", "소입2존 3월 ±3σ (1점)", "3월 소입2존 ±3σ", (df5["소입로 온도 2 Zone"] - limB_q2["mu"]).abs() > 3 * limB_q2["sig"], p2_b, 80),
        eval_rule("B2", "B", "소입2존 3월 ±3σ (2점연속)", "3월 2연속", consec_2((df5["소입로 온도 2 Zone"] - limB_q2["mu"]).abs() > 3 * limB_q2["sig"]), p2_b, 80),
        eval_rule("B3", "B", "소입2존 3월 비모수", "3월 소입2존 비모수", (df5["소입로 온도 2 Zone"] < q2_m_lo) | (df5["소입로 온도 2 Zone"] > q2_m_hi), p2_b, 80),
        eval_rule("B4", "B", "소입1존 3월 비모수", "소입1존 3월 비모수", (df5["소입로 온도 1 Zone"] < q1_m_lo) | (df5["소입로 온도 1 Zone"] > q1_m_hi), p2_b, 80),
        eval_rule("B5", "B", f"2시간 롤링 온도폭 >= 3월 P95 ({mar_span_95:.1f}°C)", "2h롤링 P95", q1_roll_span >= mar_span_95, p2_b, 80),
        eval_rule("B6", "B", f"1분 CP 3월 비모수 ([{cp_m_lo:.3f}, {cp_m_hi:.3f}])", "3월 CP 비모수", (cp_1m > 0.35) & ((cp_1m < cp_m_lo) | (cp_1m > cp_m_hi)), p2_b, 80),
    ]

    payload = {
        "prob_accum_72_pct": round((1 - 0.96**72) * 100, 1),
        "limits": {
            "A_q1_3s": [round(limA_q1["mu"] - 3 * limA_q1["sig"], 2), round(limA_q1["mu"] + 3 * limA_q1["sig"], 2)],
            "A_q2_3s": [round(limA_q2["mu"] - 3 * limA_q2["sig"], 2), round(limA_q2["mu"] + 3 * limA_q2["sig"], 2)],
            "A_q1_np": [round(float(q1_p1_lo), 2), round(float(q1_p1_hi), 2)],
            "A_d2_3s": [round(limA_d2["mu"] - 3 * limA_d2["sig"], 2), round(limA_d2["mu"] + 3 * limA_d2["sig"], 2)],
            "B_q2_3s": [round(limB_q2["mu"] - 3 * limB_q2["sig"], 2), round(limB_q2["mu"] + 3 * limB_q2["sig"], 2)],
            "B_q2_np": [round(float(q2_m_lo), 2), round(float(q2_m_hi), 2)],
            "B_q1_np": [round(float(q1_m_lo), 2), round(float(q1_m_hi), 2)],
            "B_roll95": round(mar_span_95, 1),
            "B_cp_np": [round(cp_m_lo, 4), round(cp_m_hi, 4)],
        },
        "rules": rules,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    print(f"\nSaved payload: {OUT_JSON} ({OUT_JSON.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
