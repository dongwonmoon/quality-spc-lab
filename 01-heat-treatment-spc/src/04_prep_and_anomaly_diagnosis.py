from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

# Load quality + compute Laney p' flags
qdf = pd.read_excel(RAW / "열처리_품질데이터.xlsx").copy()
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
qdf["q3_risk"] = qdf["ppm"] >= qdf["ppm"].quantile(0.75)

ooc_lots = set(qdf.loc[qdf["laney_ooc"], "배정번호"].astype(int))
print(f"Laney OOC lots ({len(ooc_lots)}): {sorted(ooc_lots)}")

# Load raw & prep
raw = pd.read_csv(RAW / "data.csv", encoding="cp949")
prep = pd.read_csv(RAW / "품질전처리후데이터.csv", encoding="cp949")

print("\n" + "=" * 75)
print("PART A: data.csv vs 품질전처리후데이터.csv — 무엇을 어떻게 바꿨는가?")
print("=" * 75)
check_cols = [
    "소입로 CP 값", "건조 2존 OP", "소입3존 OP", "소입1존 OP",
    "건조로 온도 1 Zone", "건조로 온도 2 Zone",
    "솔트조 온도 1 Zone", "솔트 컨베이어 온도 1 Zone",
]
for col in check_cols:
    r_s = raw[col]
    p_s = prep[col]
    # Non-NA values that changed
    non_na_diff = r_s.notna() & p_s.notna() & (np.abs(r_s - p_s) > 1e-9)
    na_filled = r_s.isna() & p_s.notna()
    n_non_na = int(non_na_diff.sum())
    n_na = int(na_filled.sum())
    print(f"\n[{col}] NA 채움: {n_na:,}건 | 정상값→변경: {n_non_na:,}건")
    if n_non_na > 0:
        rv = r_s[non_na_diff]
        pv = p_s[non_na_diff]
        print(f"  원본 변경대상 분포: min={rv.min():.4f}, p10={rv.quantile(0.1):.4f}, med={rv.median():.4f}, p90={rv.quantile(0.9):.4f}, max={rv.max():.4f}")
        print(f"  전처리 후 값 분포:  min={pv.min():.4f}, med={pv.median():.4f}, max={pv.max():.4f}, unique={pv.nunique()}")
        # Check if changed cells hit OOC lots
        lots_hit = raw.loc[non_na_diff, "배정번호"].astype(int)
        in_ooc = lots_hit.isin(ooc_lots).mean() * 100
        base_ooc = raw["배정번호"].astype(int).isin(ooc_lots).mean() * 100
        print(f"  변경 셀 중 이상8배치 비율: {in_ooc:.2f}% (전체 행 중 이상8배치 비중: {base_ooc:.2f}%)")

print("\n" + "=" * 75)
print("PART B: 원본 data.csv 기준 — 이상 8개 배치 vs 정상 128개 배치 센서 대조")
print("=" * 75)
sensor_cols = [c for c in raw.columns[2:] if c != "소입로 CP 모니터 값"]

# Compute per-batch stats
g = raw.groupby("배정번호")
feat = pd.DataFrame(index=qdf["배정번호"].astype(int))
feat["rows"] = g.size()
for col in sensor_cols:
    s_g = g[col]
    feat[f"{col}__mean"] = s_g.mean()
    feat[f"{col}__std"] = s_g.std()
    feat[f"{col}__q99_q01"] = s_g.quantile(0.99) - s_g.quantile(0.01)
    feat[f"{col}__max_abs_dev"] = (raw[col] - raw[col].median()).abs().groupby(raw["배정번호"]).max()

# Add OP saturation rate (>= 95%)
for op_col in ["건조 1존 OP", "소입1존 OP", "소입2존 OP", "소입3존 OP", "소입4존 OP"]:
    feat[f"{op_col}__sat95_pct"] = (raw[op_col] >= 95.0).groupby(raw["배정번호"]).mean() * 100

merged = qdf.set_index("배정번호").join(feat)

# 1. Rank features by Mann-Whitney U (Laney OOC 8 vs Normal 128) & Spearman with PPM
rows_out = []
ooc_mask = merged["laney_ooc"].values
ppm_vals = merged["ppm"].values
for fc in feat.columns:
    v_ooc = merged.loc[ooc_mask, fc].dropna()
    v_norm = merged.loc[~ooc_mask, fc].dropna()
    if len(v_ooc) < 3 or v_ooc.nunique() <= 1 and v_norm.nunique() <= 1:
        continue
    u_stat, p_mw = stats.mannwhitneyu(v_ooc, v_norm, alternative="two-sided")
    rho, p_sp = stats.spearmanr(merged[fc], ppm_vals, nan_policy="omit")
    rows_out.append({
        "feature": fc,
        "norm_med": v_norm.median(),
        "ooc8_med": v_ooc.median(),
        "mw_p": p_mw,
        "spearman_rho": rho,
        "sp_p": p_sp,
    })

res = pd.DataFrame(rows_out).sort_values("mw_p")
print("\n[Top 15 피처 — 이상 8개 배치 vs 정상 128개 배치 (Mann-Whitney p-value 순)]")
print(res.head(15).to_string(index=False, float_format=lambda x: f"{x:.4f}"))

print("\n[Top 15 피처 — 전체 136개 배치 연속 불량률(PPM)과의 Spearman 상관계수 순]")
res_sp = res.reindex(res["spearman_rho"].abs().sort_values(ascending=False).index)
print(res_sp.head(15).to_string(index=False, float_format=lambda x: f"{x:.4f}"))

# Also check total qty / duration vs PPM
for extra in ["총수량", "rows"]:
    rho, p_sp = stats.spearmanr(merged[extra], merged["ppm"])
    print(f"\n[{extra} vs PPM] Spearman rho = {rho:.4f} (p = {p_sp:.4f})")

# Print key sensor summaries for the 8 OOC batches vs Normal median
print("\n[이상 8개 배치 개별 프로파일 vs 정상 128개 중앙값]")
key_show = [
    "batch_idx", "작업일_dt", "ppm",
    "소입로 온도 1 Zone__mean", "소입로 온도 1 Zone__std",
    "소입로 온도 2 Zone__std", "소입로 CP 값__mean", "소입로 CP 값__std",
    "소입1존 OP__mean", "솔트조 온도 1 Zone__mean", "건조 2존 OP__mean",
]
sub8 = merged.loc[ooc_mask, key_show].copy()
sub8["작업일_dt"] = sub8["작업일_dt"].dt.strftime("%Y-%m-%d")
norm_row = {"batch_idx": 0, "작업일_dt": "NORMAL_MED", "ppm": merged.loc[~ooc_mask, "ppm"].median()}
for c in key_show[3:]:
    norm_row[c] = merged.loc[~ooc_mask, c].median()
sub_all = pd.concat([pd.DataFrame([norm_row], index=["정상중앙"]), sub8])
print(sub_all.to_string(float_format=lambda x: f"{x:.3f}"))
