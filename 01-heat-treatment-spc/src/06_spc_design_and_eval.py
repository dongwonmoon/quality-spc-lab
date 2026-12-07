"""
Step 5:
1) Waveform anatomy: #2 (normal), #64 (4/18 worst defect), #99 (highest q2_std, normal defect), #110 (6/15 cluster peak)
2) Regime-shift & confounding test (Jan-Feb vs Mar-Jun vs Jul)
3) 1-sec autocorrelation SPC remedies comparison:
   - Textbook 1-sec I-MR
   - Resampled I-MR (1-min, 5-min, 15-min, 30-min)
   - AR(1) residual I-MR (1-min)
   - Batch-level dispersion chart (q2_std & d2_span)
4) Process capability (Cp/Pp) inflation under naive 1-sec sigma_hat
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path("/Users/dongwon/workspace/quality-spc-lab/01-heat-treatment-spc")
RAW = ROOT / "data" / "raw"
REPORT = ROOT / "report"

qdf = pd.read_excel(RAW / "열처리_품질데이터.xlsx")
qdf["작업일_dt"] = pd.to_datetime(qdf["작업일"])
qdf["p"] = qdf["불량수량"] / qdf["총수량"]
qdf["ppm"] = qdf["p"] * 1e6
qdf = qdf.sort_values(["작업일_dt", "배정번호"]).reset_index(drop=True)
qdf["batch_idx"] = np.arange(1, len(qdf) + 1)

# Laney p' OOC flags
p_bar = qdf["불량수량"].sum() / qdf["총수량"].sum()
sigma_p = np.sqrt(p_bar * (1 - p_bar) / qdf["총수량"])
z_i = (qdf["p"] - p_bar) / sigma_p
sigma_z = np.mean(np.abs(np.diff(z_i))) / 1.128
qdf["laney_ooc"] = (qdf["p"] > p_bar + 3 * sigma_p * sigma_z).astype(int)

cols = [
    "배정번호", "TAG_MIN",
    "소입로 온도 1 Zone", "소입로 온도 2 Zone", "소입1존 OP", "소입2존 OP",
    "건조로 온도 2 Zone", "건조 2존 OP", "소입로 CP 값"
]
raw = pd.read_csv(RAW / "data.csv", encoding="cp949", usecols=cols)
raw["측정일시_dt"] = pd.to_datetime(raw["TAG_MIN"])

# --- 1. Per-batch summary for regime shift & confounding check ---
def batch_summary(g):
    q1 = g["소입로 온도 1 Zone"].dropna()
    q2 = g["소입로 온도 2 Zone"].dropna()
    d2 = g["건조로 온도 2 Zone"].dropna()
    op1 = g["소입1존 OP"].dropna()
    ts = g["측정일시_dt"]
    dt_sec = ts.diff().dt.total_seconds().dropna()
    return pd.Series({
        "rows": len(g),
        "dur_hr": (ts.iloc[-1] - ts.iloc[0]).total_seconds() / 3600.0,
        "max_gap_sec": float(dt_sec.max()) if len(dt_sec) else 0.0,
        "gaps_gt_60s": int((dt_sec > 60).sum()),
        "q1_std": q1.std(),
        "q2_mean": q2.mean(),
        "q2_std": q2.std(),
        "q2_min": q2.min(),
        "q2_max": q2.max(),
        "d2_span": d2.quantile(0.99) - d2.quantile(0.01),
        "d2_std": d2.std(),
        "op1_mean": op1.mean(),
        "op1_sat95": (op1 >= 95).mean() * 100.0,
    })

bsum = raw.groupby("배정번호", sort=False).apply(batch_summary, include_groups=False).reset_index()
df = qdf.merge(bsum, on="배정번호", how="left")

# Regime definition visible from plot:
# Regime 1: #1~#25 (Jan-Feb / early Mar), Regime 2: #26~#125 (Mar-early Jul), Regime 3: #126~#136 (mid-Jul)
def get_regime(idx):
    if idx <= 25:
        return "R1_JanFeb (#1-25)"
    elif idx <= 125:
        return "R2_MarJun (#26-125)"
    else:
        return "R3_MidJul (#126-136)"

df["regime"] = df["batch_idx"].apply(get_regime)
print("=== 1. REGIME SHIFT CHECK ===")
reg_tbl = df.groupby("regime").agg(
    n=("batch_idx", "count"),
    ppm_med=("ppm", "median"),
    ppm_mean=("ppm", "mean"),
    ooc_cnt=("laney_ooc", "sum"),
    q1_std_med=("q1_std", "median"),
    q2_std_med=("q2_std", "median"),
    d2_span_med=("d2_span", "median"),
    op1_mean_med=("op1_mean", "median"),
    dur_hr_med=("dur_hr", "median"),
)
print(reg_tbl.to_string())

print("\n=== 2. CONFOUNDING CHECK: CORRELATION OVERALL vs WITHIN R2 (#26-125) ===")
for name, sub in [("All 136", df), ("Within R2 (#26-125, n=100)", df[df["regime"] == "R2_MarJun (#26-125)"])]:
    print(f"\n[{name}]")
    for col in ["d2_span", "d2_std", "q1_std", "q2_std", "op1_sat95"]:
        rho, pval = stats.spearmanr(sub[col], sub["ppm"])
        print(f"  {col:12s} vs ppm: rho={rho:+.3f}, p={pval:.4f}")

# --- 3. Waveform anatomy of #2, #64, #99, #110 ---
targets = [
    (2, "Normal baseline"),
    (64, "4/18 Worst defect (3685 PPM)"),
    (99, "Highest q2_std, Normal (206 PPM)"),
    (110, "6/15 3-day cluster peak (1727 PPM)"),
]
print("\n=== 3. WAVEFORM ANATOMY (#2, #64, #99, #110) ===")
wave_payload = {}
for bidx, label in targets:
    row = df[df["batch_idx"] == bidx].iloc[0]
    lot_id = int(row["배정번호"])
    sub = raw[raw["배정번호"] == lot_id].sort_values("측정일시_dt").copy()
    t0 = sub["측정일시_dt"].iloc[0]
    sub["min"] = (sub["측정일시_dt"] - t0).dt.total_seconds() / 60.0
    dt_sec = sub["측정일시_dt"].diff().dt.total_seconds().dropna()

    # Check FFT dominant cycle on 1-min resampled q1 and q2
    s1m = sub.set_index("측정일시_dt")[["소입로 온도 1 Zone", "소입로 온도 2 Zone", "건조로 온도 2 Zone", "소입1존 OP"]].resample("1min").mean().ffill().bfill()
    q2_arr = s1m["소입로 온도 2 Zone"].values
    q2_centered = q2_arr - q2_arr.mean()
    freqs = np.fft.rfftfreq(len(q2_centered), d=1.0)  # cycles per min
    amps = np.abs(np.fft.rfft(q2_centered))
    amps[0] = 0
    # ignore ultra-low freq (>120 min period)
    mask = freqs >= (1.0 / 120.0)
    dom_freq = freqs[mask][np.argmax(amps[mask])] if mask.any() else np.nan
    dom_period = (1.0 / dom_freq) if dom_freq > 0 else np.nan

    # Count excursions of q2 outside [859, 861] and q1 < 850
    q2_s = sub["소입로 온도 2 Zone"].dropna()
    q1_s = sub["소입로 온도 1 Zone"].dropna()
    d2_s = sub["건조로 온도 2 Zone"].dropna()
    print(f"\n#{bidx} (Lot {lot_id}, {row['작업일_dt'].strftime('%Y-%m-%d')}) — {label}")
    print(f"  PPM={row['ppm']:.1f}, n={int(row['총수량'])}, dur={row['dur_hr']:.2f}h ({len(sub)} rows), max_gap={dt_sec.max():.0f}s, gaps>60s={(dt_sec>60).sum()}")
    print(f"  Q1: mean={q1_s.mean():.2f}, std={q1_s.std():.3f}, min={q1_s.min():.2f}, max={q1_s.max():.2f}, <850C={(q1_s<850).mean()*100:.2f}%")
    print(f"  Q2: mean={q2_s.mean():.2f}, std={q2_s.std():.3f}, min={q2_s.min():.2f}, max={q2_s.max():.2f}, |x-860|>1C={((q2_s-860).abs()>1.0).mean()*100:.2f}%, |x-860|>1.5C={((q2_s-860).abs()>1.5).mean()*100:.2f}%")
    print(f"  D2: mean={d2_s.mean():.2f}, std={d2_s.std():.3f}, P99-P01={d2_s.quantile(0.99)-d2_s.quantile(0.01):.2f}, min={d2_s.min():.2f}, max={d2_s.max():.2f}")
    print(f"  Q2 dominant oscillation period (1-min FFT): {dom_period:.1f} min")

    # Downsample to 1-min arrays for HTML visual
    mins = np.arange(len(s1m))
    wave_payload[str(bidx)] = {
        "lot": lot_id,
        "date": row["작업일_dt"].strftime("%Y-%m-%d"),
        "ppm": round(float(row["ppm"]), 1),
        "dur_hr": round(float(row["dur_hr"]), 2),
        "q2_std": round(float(q2_s.std()), 3),
        "q1_std": round(float(q1_s.std()), 3),
        "d2_span": round(float(d2_s.quantile(0.99) - d2_s.quantile(0.01)), 2),
        "period_min": round(float(dom_period), 1) if np.isfinite(dom_period) else None,
        "t": [int(m) for m in mins],
        "q1": [round(float(v), 2) for v in s1m["소입로 온도 1 Zone"].values],
        "q2": [round(float(v), 3) for v in s1m["소입로 온도 2 Zone"].values],
        "d2": [round(float(v), 2) for v in s1m["건조로 온도 2 Zone"].values],
        "op1": [round(float(v), 1) for v in s1m["소입1존 OP"].values],
    }

# --- 4. 1-sec Autocorrelation SPC Remedies Comparison ---
# Evaluate on Lot #2 (normal baseline) AND across 20 normal lots to get stable average false-alarm rate!
print("\n=== 4. SPC REMEDIES COMPARISON ON NORMAL LOTS (Q2 TEMP) ===")
# Pick Lot #2 for detailed Phase I illustration, and also average over 15 normal R2 lots (#26-#45 excluding any weird ones)
normal_lots_all = df[df["laney_ooc"] == 0]["배정번호"].values
sample_normal_lots = df[(df["laney_ooc"] == 0) & (df["rows"] >= 10000)].iloc[::6]["배정번호"].values  # ~20 representative normal lots

def eval_imr_on_series(x):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 6:
        return None
    mu = np.mean(x)
    sd_true = np.std(x, ddof=1)
    mr_bar = np.mean(np.abs(np.diff(x)))
    sd_mr = mr_bar / 1.128
    acf1 = np.corrcoef(x[:-1], x[1:])[0, 1]
    ooc = np.mean(np.abs(x - mu) > 3 * sd_mr) * 100.0
    return {"n": len(x), "acf1": acf1, "sd_true": sd_true, "sd_mr": sd_mr, "ratio": sd_true / sd_mr, "ooc_pct": ooc}

def eval_ar1_resid(x):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    mu = np.mean(x)
    xc = x - mu
    phi = np.dot(xc[:-1], xc[1:]) / np.dot(xc[:-1], xc[:-1])
    resid = xc[1:] - phi * xc[:-1]
    mr_bar = np.mean(np.abs(np.diff(resid)))
    sd_mr = mr_bar / 1.128
    sd_true = np.std(resid, ddof=1)
    acf1 = np.corrcoef(resid[:-1], resid[1:])[0, 1]
    ooc = np.mean(np.abs(resid - np.mean(resid)) > 3 * sd_mr) * 100.0
    return {"n": len(resid), "phi": phi, "acf1": acf1, "sd_true": sd_true, "sd_mr": sd_mr, "ratio": sd_true / sd_mr, "ooc_pct": ooc}

# Detailed on Lot #2 (102585)
lot2 = raw[raw["배정번호"] == 102585].sort_values("측정일시_dt").set_index("측정일시_dt")["소입로 온도 2 Zone"].dropna()
print("\n[Lot #2 (102585) — Normal baseline, 3.76 hr]")
spc_rows = []
configs = [
    ("1초 원시 I-MR", lot2.values),
    ("1분 평균 I-MR", lot2.resample("1min").mean().dropna().values),
    ("5분 평균 I-MR", lot2.resample("5min").mean().dropna().values),
    ("5분 간격 점추출 I-MR", lot2.iloc[::300].values),
    ("10분 간격 점추출 I-MR", lot2.iloc[::600].values),
    ("15분 평균 I-MR", lot2.resample("15min").mean().dropna().values),
]
for name, vals in configs:
    r = eval_imr_on_series(vals)
    # Spec illustration: ±3°C around 860°C (USL=863, LSL=857, tol=6°C)
    cp_est = 6.0 / (6.0 * r["sd_mr"])
    pp_true = 6.0 / (6.0 * r["sd_true"])
    print(f"  {name:18s} | n={r['n']:5d} | ACF1={r['acf1']:+.4f} | true_sd={r['sd_true']:.4f} | mr_sd={r['sd_mr']:.4f} | underest={r['ratio']:5.2f}x | OOC={r['ooc_pct']:5.2f}% | Cp(±3C)={cp_est:5.2f} (Pp={pp_true:.2f})")
    spc_rows.append({"method": name, "n": r["n"], "acf1": round(r["acf1"], 4), "sd_true": round(r["sd_true"], 4), "sd_mr": round(r["sd_mr"], 4), "underest": round(r["ratio"], 2), "ooc_pct": round(r["ooc_pct"], 2), "cp_3c": round(cp_est, 2), "pp_3c": round(pp_true, 2)})

# AR(1) residual on 1-min resampled Lot #2
s1m_lot2 = lot2.resample("1min").mean().dropna().values
r_ar1 = eval_ar1_resid(s1m_lot2)
print(f"  {'1분 AR(1) 잔차 I-MR':18s} | n={r_ar1['n']:5d} | phi={r_ar1['phi']:.3f} | ACF1={r_ar1['acf1']:+.4f} | resid_sd={r_ar1['sd_true']:.4f} | mr_sd={r_ar1['sd_mr']:.4f} | underest={r_ar1['ratio']:5.2f}x | OOC={r_ar1['ooc_pct']:5.2f}%")

# Also AR(1) on 1-sec raw Lot #2
r_ar1_1s = eval_ar1_resid(lot2.values)
print(f"  {'1초 AR(1) 잔차 I-MR':18s} | n={r_ar1_1s['n']:5d} | phi={r_ar1_1s['phi']:.5f} | ACF1={r_ar1_1s['acf1']:+.4f} | resid_sd={r_ar1_1s['sd_true']:.4f} | mr_sd={r_ar1_1s['sd_mr']:.4f} | underest={r_ar1_1s['ratio']:5.2f}x | OOC={r_ar1_1s['ooc_pct']:5.2f}%")

# Multi-lot average across ~20 normal lots to verify robustness
print(f"\n[Average across {len(sample_normal_lots)} representative normal lots]")
agg = {k: [] for k in ["1s", "1m", "5m_avg", "5m_pt", "10m_pt", "15m_avg", "ar1_1m"]}
for lid in sample_normal_lots:
    s = raw[raw["배정번호"] == lid].sort_values("측정일시_dt").set_index("측정일시_dt")["소입로 온도 2 Zone"].dropna()
    agg["1s"].append(eval_imr_on_series(s.values))
    for key, vals in [
        ("1m", s.resample("1min").mean().dropna().values),
        ("5m_avg", s.resample("5min").mean().dropna().values),
        ("5m_pt", s.iloc[::300].values),
        ("10m_pt", s.iloc[::600].values),
        ("15m_avg", s.resample("15min").mean().dropna().values),
    ]:
        res = eval_imr_on_series(vals)
        if res:
            agg[key].append(res)
    agg["ar1_1m"].append(eval_ar1_resid(s.resample("1min").mean().dropna().values))

multi_summary = []
for key, label in [
    ("1s", "1초 원시 I-MR"),
    ("1m", "1분 평균 I-MR"),
    ("5m_avg", "5분 평균 I-MR"),
    ("5m_pt", "5분 점추출 I-MR"),
    ("10m_pt", "10분 점추출 I-MR"),
    ("15m_avg", "15분 평균 I-MR"),
    ("ar1_1m", "1분 AR(1) 잔차"),
]:
    lst = agg[key]
    acf1_m = np.mean([d["acf1"] for d in lst])
    ooc_m = np.mean([d["ooc_pct"] for d in lst])
    rat_m = np.mean([d["ratio"] for d in lst])
    sd_m = np.mean([d["sd_true"] for d in lst])
    print(f"  {label:16s} (n_lots={len(lst):2d}) | mean ACF1={acf1_m:+.3f} | mean sd={sd_m:.3f} | underest={rat_m:5.2f}x | mean OOC={ooc_m:5.2f}%")
    multi_summary.append({"label": label, "acf1": round(float(acf1_m), 3), "sd": round(float(sd_m), 3), "underest": round(float(rat_m), 2), "ooc": round(float(ooc_m), 2)})

# Quick check: Does batch duration confound q1_std / q2_std / d2_span? (e.g., startup transient effect!)
print("\n=== 4B. STARTUP/TRANSIENT CHECK: DURATION vs DISPERSION ===")
for col in ["q1_std", "q2_std", "d2_span", "ppm"]:
    rho, pval = stats.spearmanr(df["dur_hr"], df[col])
    print(f"  dur_hr vs {col:10s}: rho={rho:+.3f}, p={pval:.4f}")
for bidx, label in targets:
    w = wave_payload[str(bidx)]
    q2a = np.array(w["q2"])
    n3 = len(q2a) // 3
    print(f"  #{bidx} Q2 std by third: first={np.std(q2a[:n3]):.3f}, mid={np.std(q2a[n3:2*n3]):.3f}, last={np.std(q2a[2*n3:]):.3f}")

# --- 5. Batch-level I-MR on q2_std & d2_span (Checking autocorrelation across batches!) ---
print("\n=== 5. BATCH-LEVEL DISPERSION MONITORING (136 BATCHES) ===")
for col in ["q2_mean", "q2_std", "q1_std", "d2_span"]:
    v = df[col].values
    acf1 = np.corrcoef(v[:-1], v[1:])[0, 1]
    mr_sd = np.mean(np.abs(np.diff(v))) / 1.128
    ucl = np.mean(v) + 3 * mr_sd
    ooc_all = int((v > ucl).sum())
    ooc_in_laney = int(((v > ucl) & (df["laney_ooc"] == 1)).sum())
    print(f"  {col:10s} | batch lag-1 ACF={acf1:+.3f} | mean={np.mean(v):.3f} | mr_sd={mr_sd:.3f} | UCL(3s)={ucl:.3f} | OOC={ooc_all}/136 (Laney겹침={ooc_in_laney}/8)")

# Save payload JSON for Step 5 HTML visualization
out_json = REPORT / "step5_payload.json"
out_json.write_text(json.dumps({
    "waves": wave_payload,
    "lot2_spc": spc_rows,
    "multi_spc": multi_summary,
}, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved payload: {out_json}")
