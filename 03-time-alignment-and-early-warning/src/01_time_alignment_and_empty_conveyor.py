"""Episode 3 Part 1: Physical lag restoration, empty-conveyor incidence, and -80m time alignment."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "01-heat-treatment-spc" / "data" / "raw"
REPORT_DIR = Path(__file__).resolve().parents[1] / "report"
OUT_JSON = REPORT_DIR / "part1_alignment_payload.json"

SHIFT_MIN = 80
CLUSTER_IDS = {64, 65, 108, 109, 110}
SINGLE_IDS = {22, 58, 101}


def load_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    qdf = pd.read_excel(RAW_DIR / "열처리_품질데이터.xlsx").copy()
    qdf["작업일_dt"] = pd.to_datetime(qdf["작업일"])
    qdf = qdf.sort_values(["작업일_dt", "배정번호"]).reset_index(drop=True)
    qdf["batch_idx"] = np.arange(1, len(qdf) + 1)
    qdf["p"] = qdf["불량수량"] / qdf["총수량"]
    qdf["ppm"] = qdf["p"] * 1e6

    # Laney p' OOC flags (identical to Episode 1)
    p_bar = qdf["불량수량"].sum() / qdf["총수량"].sum()
    se_i = np.sqrt(p_bar * (1 - p_bar) / qdf["총수량"])
    z_i = (qdf["p"] - p_bar) / se_i
    sigma_z = np.abs(np.diff(z_i)).mean() / 1.128
    qdf["ucl_ppm"] = (p_bar + 3 * se_i * sigma_z) * 1e6
    qdf["laney_ooc"] = qdf["ppm"] > qdf["ucl_ppm"]

    def regime(idx: int) -> str:
        if idx <= 25:
            return "1~2월 (#1~25)"
        if idx <= 125:
            return "3~6월 (#26~125)"
        return "7월 (#126~136)"

    qdf["regime"] = qdf["batch_idx"].map(regime)

    raw = pd.read_csv(RAW_DIR / "data.csv", encoding="cp949")
    raw["ts"] = pd.to_datetime(raw["TAG_MIN"])
    raw = raw.sort_values("ts").reset_index(drop=True)
    bounds = raw.groupby("배정번호")["ts"].agg(["min", "max", "count"]).reindex(qdf["배정번호"])
    return qdf, raw, bounds


def count_events(op_series: pd.Series, thresh: float = 20.0, min_dur: int = 3) -> tuple[int, int]:
    """Count contiguous low-OP episodes (>= min_dur min) and total low-OP minutes."""
    s = op_series.dropna()
    if len(s) == 0:
        return 0, 0
    low = s < thresh
    total_low = int(low.sum())
    events = 0
    run_len = 0
    prev_t = None
    for t, is_low in zip(s.index, low.values):
        gap = (t - prev_t).total_seconds() / 60.0 if prev_t is not None else 1.0
        if gap > 3.0:
            if run_len >= min_dur:
                events += 1
            run_len = 0
        if is_low:
            run_len += 1
        else:
            if run_len >= min_dur:
                events += 1
            run_len = 0
        prev_t = t
    if run_len >= min_dur:
        events += 1
    return events, total_low


def span99_01(s: pd.Series) -> float:
    v = s.dropna()
    return float(v.quantile(0.99) - v.quantile(0.01)) if len(v) >= 5 else np.nan


def std_s(s: pd.Series) -> float:
    v = s.dropna()
    return float(v.std()) if len(v) >= 5 else np.nan


def zone_lag(col: str) -> int:
    if "소입" in col:
        return 80
    if "솔트" in col:
        return 50
    if "세정" in col:
        return 15
    return 0


def main() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    qdf, raw, bounds = load_data()

    sensor_cols = [c for c in raw.columns[2:] if c not in ("소입로 CP 모니터 값", "ts")]
    df1m = raw.set_index("ts")[sensor_cols].resample("1min").mean().dropna(how="all")

    # 1. Full 7-month CCF between Quench Zone 2 and Drying Zone 2 (1-min grid)
    full_grid = pd.date_range(df1m.index.min(), df1m.index.max(), freq="1min")
    ccf_df = df1m[["소입로 온도 2 Zone", "건조로 온도 2 Zone"]].reindex(full_grid)
    q2_all = ccf_df["소입로 온도 2 Zone"]
    d2_all = ccf_df["건조로 온도 2 Zone"]

    print("=== 1. 7개월 전체 CCF (소입로 2존 → 건조로 2존, +lag분 이동) ===")
    ccf_summary = {}
    for lag in [0, 64, 75, 76, 77, 88]:
        r = float(q2_all.corr(d2_all.shift(-lag)))
        ccf_summary[str(lag)] = round(r, 4)
        print(f"  lag=+{lag:2d} min: r = {r:+.4f}")

    # Individual batch alignment checks (#64 forward, #99 backward)
    print("\n=== 1b. 개별 배치 포개기 검증 (#64, #99) ===")
    for b, mode in [(64, "forward"), (99, "backward")]:
        lot = int(qdf.loc[qdf["batch_idx"] == b, "배정번호"].iloc[0])
        t0, t1 = bounds.loc[lot, "min"], bounds.loc[lot, "max"]
        n = int(round((t1 - t0).total_seconds() / 60.0))
        if mode == "forward":
            a = ccf_df.loc[t0.floor("min") : t0.floor("min") + pd.Timedelta(minutes=n - 1), "소입로 온도 2 Zone"].values
            b0 = t0.floor("min") + pd.Timedelta(minutes=76)
            d = ccf_df.loc[b0 : b0 + pd.Timedelta(minutes=n - 1), "건조로 온도 2 Zone"].values
        else:
            a0 = t0.floor("min") - pd.Timedelta(minutes=76)
            a = ccf_df.loc[a0 : a0 + pd.Timedelta(minutes=n - 1), "소입로 온도 2 Zone"].values
            d = ccf_df.loc[t0.floor("min") : t0.floor("min") + pd.Timedelta(minutes=n - 1), "건조로 온도 2 Zone"].values
        mask = ~np.isnan(a) & ~np.isnan(d)
        r_pair = float(np.corrcoef(a[mask], d[mask])[0, 1])
        print(f"  #{b} ({mode}, lag=+76m): r = {r_pair:+.4f} (n={int(mask.sum())} min)")

    # 2. Lot continuity & -80m coverage
    gaps_min = (bounds["min"].values[1:] - bounds["max"].values[:-1]) / np.timedelta64(1, "m")
    prev_logs = np.array([
        len(df1m.loc[bounds.loc[lot, "min"] - pd.Timedelta(minutes=SHIFT_MIN) : bounds.loc[lot, "min"] - pd.Timedelta(minutes=1)])
        for lot in qdf["배정번호"]
    ])
    avg_dur_h = float(((bounds["max"] - bounds["min"]).dt.total_seconds() / 3600.0).mean())

    print("\n=== 2. 로트 연속성 및 -80분 이전 로그 유무 ===")
    print(f"  연속 가동(공백 <= 10분): {(gaps_min <= 10).sum()} / {len(gaps_min)} ({(gaps_min <= 10).mean()*100:.1f}%)")
    print(f"  단기 정지(10~120분)    : {((gaps_min > 10) & (gaps_min <= 120)).sum()} / {len(gaps_min)}")
    print(f"  장기 정지(> 2시간)     : {(gaps_min > 120).sum()} / {len(gaps_min)}")
    print(f"  로트 시작 전 80분 공백 : {(prev_logs == 0).sum()} / 136 (평균 로트 가동시간 {avg_dur_h:.2f}h)")

    # 3. Per-lot raw vs -80m metrics
    records = []
    for _, row in qdf.iterrows():
        b = int(row["batch_idx"])
        lot = int(row["배정번호"])
        t0, t1 = bounds.loc[lot, "min"], bounds.loc[lot, "max"]
        dur_hr = max(1.0, (t1 - t0).total_seconds() / 60.0) / 60.0

        w_raw = df1m.loc[t0:t1]
        ev_raw, low_raw = count_events(w_raw["소입1존 OP"], thresh=20.0, min_dur=3)
        raw_valid = int(w_raw["소입1존 OP"].notna().sum())

        w_sh = df1m.loc[t0 - pd.Timedelta(minutes=SHIFT_MIN) : t1 - pd.Timedelta(minutes=SHIFT_MIN)]
        ev_sh, low_sh = count_events(w_sh["소입1존 OP"], thresh=20.0, min_dur=3)
        sh_valid = int(w_sh["소입1존 OP"].notna().sum())
        coverage = min(1.0, sh_valid / max(1.0, raw_valid))

        group = 1 if b in CLUSTER_IDS else (2 if b in SINGLE_IDS else 0)
        records.append({
            "batch_idx": b,
            "lot": lot,
            "date": str(row["작업일"])[:10],
            "mmdd": str(row["작업일"])[5:10],
            "regime": row["regime"],
            "total_qty": int(row["총수량"]),
            "defects": int(row["불량수량"]),
            "ppm": round(float(row["ppm"]), 1),
            "ucl_ppm": round(float(row["ucl_ppm"]), 1),
            "laney_ooc": bool(row["laney_ooc"]),
            "group": group,
            "dur_hr": round(dur_hr, 2),
            "coverage": round(coverage, 3),
            "raw_ev": ev_raw,
            "raw_ev_hr": ev_raw / (raw_valid / 60.0) if raw_valid >= 10 else np.nan,
            "raw_low_pct": (low_raw / raw_valid * 100.0) if raw_valid >= 10 else np.nan,
            "sh_ev": ev_sh,
            "sh_ev_hr": ev_sh / (sh_valid / 60.0) if sh_valid >= 10 else np.nan,
            "sh_low_pct": (low_sh / sh_valid * 100.0) if sh_valid >= 10 else np.nan,
            "raw_q1_span": span99_01(w_raw["소입로 온도 1 Zone"]),
            "sh_q1_span": span99_01(w_sh["소입로 온도 1 Zone"]),
            "raw_q1_std": std_s(w_raw["소입로 온도 1 Zone"]),
            "sh_q1_std": std_s(w_sh["소입로 온도 1 Zone"]),
            "raw_q2_span": span99_01(w_raw["소입로 온도 2 Zone"]),
            "sh_q2_span": span99_01(w_sh["소입로 온도 2 Zone"]),
            "sh_cp_std": std_s(w_sh["소입로 CP 값"]),
            "d2_span": span99_01(w_raw["건조로 온도 2 Zone"]),
        })

    res = pd.DataFrame(records)
    print("\n=== 3. -80분 커버리지 & 시기별 빈 컨베이어(OP < 20%, 3분↑) 비중 ===")
    print(f"  coverage >= 80%: {(res['coverage'] >= 0.8).sum()} / 136 | >= 50%: {(res['coverage'] >= 0.5).sum()} / 136")
    print(f"  전체 OP급락 >= 1회 로트: {(res['raw_ev'] >= 1).sum()} / 136 ({(res['raw_ev'] >= 1).mean()*100:.1f}%)")

    regime_summary = []
    for reg in ["1~2월 (#1~25)", "3~6월 (#26~125)", "7월 (#126~136)"]:
        sub = res[res["regime"] == reg]
        entry = {
            "regime": reg,
            "n": int(len(sub)),
            "ppm_med": round(float(sub["ppm"].median()), 1),
            "ev_hr_med": round(float(sub["raw_ev_hr"].median()), 2),
            "low_pct_med": round(float(sub["raw_low_pct"].median()), 1),
            "low_pct_mean": round(float(sub["raw_low_pct"].mean()), 1),
            "lot_pct": round(float((sub["raw_ev"] >= 1).mean() * 100), 1),
        }
        regime_summary.append(entry)
        print(
            f"  {reg:16s} (n={entry['n']:3d}) | PPM med={entry['ppm_med']:5.0f} | "
            f"OP급락/h med={entry['ev_hr_med']:.2f} | OP<20% 비중 med={entry['low_pct_med']:4.1f}% | "
            f"발생로트={entry['lot_pct']:5.1f}%"
        )

    # 4. Raw vs -80m Spearman correlation with PPM
    print("\n=== 4. Raw vs -80분 정렬 Spearman 상관 (PPM 대비) ===")
    pairs = [
        ("OP<20% 시간비율(%)", "raw_low_pct", "sh_low_pct"),
        ("OP급락 빈도(회/h)", "raw_ev_hr", "sh_ev_hr"),
        ("소입1존 온도폭(P99-P01)", "raw_q1_span", "sh_q1_span"),
        ("소입1존 온도 std", "raw_q1_std", "sh_q1_std"),
        ("소입2존 온도폭(P99-P01)", "raw_q2_span", "sh_q2_span"),
    ]
    for label, sub in [("전체 136개", res), ("3~6월 동일 구간 (#26~125)", res[res["regime"] == "3~6월 (#26~125)"])]:
        print(f"\n  [{label}, n={len(sub)}]")
        r_d2, p_d2 = stats.spearmanr(sub["d2_span"], sub["ppm"], nan_policy="omit")
        print(f"    건조2존 변동폭(출구 0분) : rho={r_d2:+.3f} (p={p_d2:.4f})")
        for name, c_raw, c_sh in pairs:
            rr, pr = stats.spearmanr(sub[c_raw], sub["ppm"], nan_policy="omit")
            rs, ps = stats.spearmanr(sub[c_sh], sub["ppm"], nan_policy="omit")
            print(f"    {name:22s}: Raw={rr:+.3f} (p={pr:.4f}) -> -80m={rs:+.3f} (p={ps:.4f})")

    # 5. Laney OOC 8 vs Normal 128 + 25°C Screening tradeoff
    print("\n=== 5. 연속사고 5개 vs 단발 3개 vs 정상 124개 (소입1존 -80m >= 25.0°C) ===")
    clust = res[res["group"] == 1]
    sing = res[res["group"] == 2]
    nrm_v = res[(res["group"] == 0) & res["sh_q1_span"].notna()]
    print(f"  연속사고 5개: {(clust['sh_q1_span'] >= 25.0).sum()}/5 (범위 {clust['sh_q1_span'].min():.1f}~{clust['sh_q1_span'].max():.1f}°C)")
    print(f"  단발이상 3개: {(sing['sh_q1_span'] >= 25.0).sum()}/3 (범위 {sing['sh_q1_span'].min():.1f}~{sing['sh_q1_span'].max():.1f}°C)")
    print(f"  정상로트    : {(nrm_v['sh_q1_span'] >= 25.0).sum()}/{len(nrm_v)} ({(nrm_v['sh_q1_span'] >= 25.0).mean()*100:.1f}%)")

    # Mann-Whitney U (OOC 8 vs Normal)
    for col, nm in [("raw_ev_hr", "Raw OP급락/h"), ("sh_q1_span", "-80m 소입1존폭"), ("d2_span", "건조2존폭")]:
        vo = res.loc[res["laney_ooc"], col].dropna()
        vn = res.loc[~res["laney_ooc"], col].dropna()
        _, p_mw = stats.mannwhitneyu(vo, vn, alternative="two-sided")
        print(f"  MW {nm:14s}: Normal med={vn.median():.2f} vs OOC8 med={vo.median():.2f} (p={p_mw:.4f})")

    # 6. 18-sensor aligned comparison: Cluster 5 vs High-swing normal 32 (multiple-testing check)
    hi_norm_ids = set(nrm_v.loc[nrm_v["sh_q1_span"] >= 25.0, "batch_idx"])
    feat_rows = []
    for _, r in qdf.iterrows():
        b, lot = int(r["batch_idx"]), int(r["배정번호"])
        t0, t1 = bounds.loc[lot, "min"], bounds.loc[lot, "max"]
        f = {"batch_idx": b}
        for c in sensor_cols:
            lag = zone_lag(c)
            s = df1m.loc[t0 - pd.Timedelta(minutes=lag) : t1 - pd.Timedelta(minutes=lag), c].dropna()
            if len(s) >= 10:
                f[f"{c}__mean"] = float(s.mean())
                f[f"{c}__std"] = float(s.std())
                f[f"{c}__span"] = float(s.quantile(0.99) - s.quantile(0.01))
                f[f"{c}__min"] = float(s.min())
                f[f"{c}__max"] = float(s.max())
        feat_rows.append(f)
    fdf = pd.DataFrame(feat_rows)
    ga = fdf[fdf["batch_idx"].isin(CLUSTER_IDS)]
    gb = fdf[fdf["batch_idx"].isin(hi_norm_ids)]
    diffs = []
    for c in fdf.columns:
        if c == "batch_idx":
            continue
        va, vb = ga[c].dropna(), gb[c].dropna()
        if len(va) < 4 or len(vb) < 10:
            continue
        _, p = stats.mannwhitneyu(va, vb, alternative="two-sided")
        diffs.append((float(p), c, float(va.median()), float(vb.median())))
    diffs.sort()
    n_sig = sum(1 for p, *_ in diffs if p < 0.05)
    print(f"\n=== 6. 18개 센서 × 5종 요약 ({len(diffs)}개 지표) 다중검정 점검: 사고5 vs 고진폭정상 {len(hi_norm_ids)} ===")
    print(f"  p < 0.05 지표 수: {n_sig} / {len(diffs)} (순수 우연 기대치 약 {len(diffs)*0.05:.1f}개)")
    for p, c, ma, mb in diffs[:5]:
        print(f"  p={p:.4f} | {c:28s} | 사고5 med={ma:.5f} vs 정상32 med={mb:.5f}")

    # Save payload for chart builder
    lots_out = []
    for _, r in res.iterrows():
        lots_out.append({
            "batch_idx": int(r["batch_idx"]),
            "mmdd": r["mmdd"],
            "ppm": float(r["ppm"]),
            "sh_q1_span": None if pd.isna(r["sh_q1_span"]) else round(float(r["sh_q1_span"]), 2),
            "raw_q1_span": None if pd.isna(r["raw_q1_span"]) else round(float(r["raw_q1_span"]), 2),
            "group": int(r["group"]),
        })

    payload = {
        "ccf_7m": ccf_summary,
        "regimes": regime_summary,
        "lots": lots_out,
        "top_diff": [{"feature": c, "p": round(p, 4)} for p, c, _, _ in diffs[:5]],
        "n_tested_features": len(diffs),
        "n_sig_features": n_sig,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    print(f"\nSaved payload: {OUT_JSON} ({OUT_JSON.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
