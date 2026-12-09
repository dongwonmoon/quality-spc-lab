"""
Episode 2 — Part 1:
1) Normality & distribution shape inspection of heat-treatment process variables
   (Skewness, Excess Kurtosis, Anderson-Darling / Shapiro-Wilk on 5-min samples & full data)
2) Stratified check across operating regimes (R1 Jan-Feb vs R2 Mar-Jun vs R3 Jul)
3) Textbook Normal Cpk/Ppk vs ISO 22514 Percentile (Non-parametric) Ppk vs Actual Out-of-Spec PPM
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path("/Users/dongwon/workspace/quality-spc-lab")
RAW = ROOT / "01-heat-treatment-spc" / "data" / "raw"
OUT = ROOT / "02-capability-and-sampling"
(OUT / "report").mkdir(parents=True, exist_ok=True)

cols = [
    "배정번호", "TAG_MIN",
    "소입로 온도 1 Zone", "소입로 온도 2 Zone",
    "건조로 온도 2 Zone", "소입로 CP 값", "소입1존 OP"
]
raw = pd.read_csv(RAW / "data.csv", encoding="cp949", usecols=cols)
raw["ts"] = pd.to_datetime(raw["TAG_MIN"])

# 5-minute point subsampling per batch to break 1-sec autocorrelation
# (sort by batch + ts, take every 300th row within each batch)
raw = raw.sort_values(["배정번호", "ts"])
sub5m = raw.groupby("배정번호", sort=False).nth(slice(None, None, 300)).reset_index(drop=True)
print(f"Full 1-sec rows: {len(raw):,} | 5-min point-subsampled rows: {len(sub5m):,}")

sensors = [
    ("소입로 온도 2 Zone", 860.0, 2.0, "소입로 2존 (860±2.0°C)"),
    ("소입로 온도 1 Zone", 860.0, 10.0, "소입로 1존 (860±10°C)"),
    ("건조로 온도 2 Zone", 100.0, 1.5, "건조로 2존 (100±1.5°C)"),
    ("소입로 CP 값", 0.45, 0.015, "소입로 CP (0.45±0.015)"),
    ("소입1존 OP", None, None, "소입 1존 OP (0~100% 출력)"),
]

print("\n=== 1. DISTRIBUTION SHAPE & NORMALITY (5-min point samples across 136 lots) ===")
summary_rows = []
hist_payload = {}

for col, target, tol, label in sensors:
    s_full = raw[col].dropna().values
    s_5m = sub5m[col].dropna().values

    mu = float(np.mean(s_5m))
    sd = float(np.std(s_5m, ddof=1))
    med = float(np.median(s_5m))
    skew = float(stats.skew(s_5m))
    kurt = float(stats.kurtosis(s_5m))  # excess kurtosis (Normal = 0)
    ad = stats.anderson(s_5m, dist="norm")
    # Also Shapiro on a random 500-point subsample to illustrate p-value
    rng = np.random.default_rng(42)
    sw_stat, sw_p = stats.shapiro(rng.choice(s_5m, size=min(500, len(s_5m)), replace=False))

    q00135 = float(np.quantile(s_5m, 0.00135))
    q50 = float(np.quantile(s_5m, 0.50))
    q99865 = float(np.quantile(s_5m, 0.99865))

    print(f"\n[{label}] (n_5m={len(s_5m):,}, n_1s={len(s_full):,})")
    print(f"  mean={mu:.4f}, median={med:.4f}, sd={sd:.4f}")
    print(f"  skew={skew:+.3f} (0=대칭), excess_kurt={kurt:+.3f} (0=정규, >0=두꺼운꼬리/뾰족)")
    print(f"  Anderson-Darling stat={ad.statistic:.2f} (5% 임계치={ad.critical_values[2]:.3f}) | Shapiro(n=500) p={sw_p:.2e}")
    print(f"  P0.135={q00135:.4f}, P50={q50:.4f}, P99.865={q99865:.4f}")

    row_rec = {
        "col": col, "label": label, "n_5m": int(len(s_5m)),
        "mean": round(mu, 4), "sd": round(sd, 4),
        "skew": round(skew, 3), "kurt": round(kurt, 3),
        "ad_stat": round(float(ad.statistic), 2),
    }

    if target is not None:
        usl, lsl = target + tol, target - tol
        # Textbook Normal Ppk (overall 5-min std)
        ppu_norm = (usl - mu) / (3 * sd)
        ppl_norm = (mu - lsl) / (3 * sd)
        ppk_norm = min(ppu_norm, ppl_norm)
        # Normal-predicted OOS PPM (two-sided)
        pred_ppm_norm = (stats.norm.sf((usl - mu) / sd) + stats.norm.cdf((lsl - mu) / sd)) * 1e6

        # ISO 22514-2 Non-parametric (Percentile) Ppk
        ppu_iso = (usl - q50) / (q99865 - q50) if q99865 > q50 else np.nan
        ppl_iso = (q50 - lsl) / (q50 - q00135) if q50 > q00135 else np.nan
        ppk_iso = min(ppu_iso, ppl_iso)

        # Actual empirical OOS PPM (on BOTH 5-min samples and full 1-sec data)
        emp_ppm_5m = float(np.mean((s_5m > usl) | (s_5m < lsl)) * 1e6)
        emp_ppm_1s = float(np.mean((s_full > usl) | (s_full < lsl)) * 1e6)

        # Equivalent Z-score from actual empirical OOS rate (half-tail equiv for comparison with 3*Ppk)
        # Note: if emp_ppm_1s > 0, Z_equiv = norm.isf(emp_rate / 2) / 3 for two-sided rough Ppk benchmark
        ppk_emp = float(stats.norm.isf(max(emp_ppm_1s / 1e6, 1e-9) / 2.0) / 3.0)

        ratio = emp_ppm_1s / pred_ppm_norm if pred_ppm_norm > 0 else np.inf
        print(f"  Spec [{lsl}, {usl}]:")
        print(f"    Textbook Normal Ppk  = {ppk_norm:.2f}  -> 예측 이탈률 = {pred_ppm_norm:8.1f} PPM")
        print(f"    ISO 22514 비모수 Ppk  = {ppk_iso:.2f}")
        print(f"    실제 관측 이탈률(1초)  = {emp_ppm_1s:8.1f} PPM (5분={emp_ppm_5m:.1f} PPM) | 실측 환산 Ppk≈{ppk_emp:.2f} | 오차={ratio:.1f}배!")

        row_rec.update({
            "lsl": lsl, "usl": usl, "target": target, "tol": tol,
            "ppk_norm": round(float(ppk_norm), 2),
            "ppk_iso": round(float(ppk_iso), 2),
            "ppk_emp": round(float(ppk_emp), 2),
            "pred_ppm_norm": round(float(pred_ppm_norm), 1),
            "emp_ppm_1s": round(float(emp_ppm_1s), 1),
            "emp_ppm_5m": round(float(emp_ppm_5m), 1),
            "miss_ratio": round(float(ratio), 1),
        })

    # Build histogram bins (clipped to P0.2 ~ P99.8 for clean visual)
    lo, hi = float(np.quantile(s_5m, 0.002)), float(np.quantile(s_5m, 0.998))
    if target is not None:
        lo = min(lo, target - tol * 1.15)
        hi = max(hi, target + tol * 1.15)
    counts, edges = np.histogram(s_5m, bins=40, range=(lo, hi), density=True)
    centers = 0.5 * (edges[:-1] + edges[1:])
    norm_pdf = stats.norm.pdf(centers, loc=mu, scale=sd)

    hist_payload[col] = {
        "meta": row_rec,
        "x": [round(float(v), 5) for v in centers],
        "hist": [round(float(v), 5) for v in counts],
        "norm": [round(float(v), 5) for v in norm_pdf],
    }
    summary_rows.append(row_rec)

# Also check SINGLE normal batch (#2, 102585) to verify whether non-normality exists even inside 1 stable lot!
print("\n=== 2. SINGLE STABLE LOT (#2, Lot 102585) NORMALITY CHECK (n_5m=45) ===")
lot2 = sub5m[sub5m["배정번호"] == 102585]
for col in ["소입로 온도 2 Zone", "소입로 온도 1 Zone", "건조로 온도 2 Zone", "소입1존 OP"]:
    v = lot2[col].dropna().values
    sw, p = stats.shapiro(v)
    print(f"  {col:18s} | n={len(v)} | skew={stats.skew(v):+.2f} | kurt={stats.kurtosis(v):+.2f} | Shapiro p-value={p:.4f}")

out_json = OUT / "report" / "part1_normality_payload.json"
out_json.write_text(json.dumps(hist_payload, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved: {out_json}")
