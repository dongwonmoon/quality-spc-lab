"""
Episode 2 — Part 2:
Attribute Acceptance Sampling (OC Curve, Consumer/Producer Risk, AOQ/ATI)
evaluated directly on the 136 actual heat-treatment lots (6,123,701 parts, 2,056 defects).
Uses exact Hypergeometric probabilities per lot.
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

qdf = pd.read_excel(RAW / "열처리_품질데이터.xlsx")
qdf["작업일_dt"] = pd.to_datetime(qdf["작업일"])
qdf = qdf.sort_values(["작업일_dt", "배정번호"]).reset_index(drop=True)
qdf["batch_idx"] = np.arange(1, len(qdf) + 1)
qdf["p"] = qdf["불량수량"] / qdf["총수량"]
qdf["ppm"] = qdf["p"] * 1e6

# Laney p' flags (exact same 8 lots from Episode 1)
p_bar = qdf["불량수량"].sum() / qdf["총수량"].sum()
se_i = np.sqrt(p_bar * (1 - p_bar) / qdf["총수량"])
z_i = (qdf["p"] - p_bar) / se_i
sigma_z = np.mean(np.abs(np.diff(z_i))) / 1.128
qdf["laney_ooc"] = (qdf["p"] > p_bar + 3 * se_i * sigma_z).astype(int)

total_N = int(qdf["총수량"].sum())
total_D = int(qdf["불량수량"].sum())
print(f"Total lots: {len(qdf)} | Total N: {total_N:,} | Total D: {total_D:,} | Incoming avg: {p_bar*1e6:.1f} PPM")
print(f"Normal 128 lots avg: {qdf.loc[qdf['laney_ooc']==0, '불량수량'].sum() / qdf.loc[qdf['laney_ooc']==0, '총수량'].sum() * 1e6:.1f} PPM")
print(f"Laney OOC 8 lots avg: {qdf.loc[qdf['laney_ooc']==1, '불량수량'].sum() / qdf.loc[qdf['laney_ooc']==1, '총수량'].sum() * 1e6:.1f} PPM")

plans = [
    ("n=100, c=0", 100, 0, "현장 관행 (100개 무결점)"),
    ("n=500, c=1", 500, 1, "ISO 2859-1 보통 (코드 N, AQL 0.10%)"),
    ("n=315, c=0", 315, 0, "ISO 2859-1 (코드 M, AQL 0.04%)"),
    ("n=500, c=0", 500, 0, "ISO 2859-1 초강화 (코드 N, AQL 0.025%)"),
    ("n=1250, c=0", 1250, 0, "고비용 대량추출 (1,250개 무결점)"),
]

print("\n=== 1. PLAN EVALUATION ON 136 ACTUAL LOTS (EXACT HYPERGEOMETRIC) ===")
plan_results = []
ooc_lots = qdf[qdf["laney_ooc"] == 1].copy()
norm_lots = qdf[qdf["laney_ooc"] == 0].copy()

for name, n, c, desc in plans:
    pa = np.array([
        stats.hypergeom.cdf(c, int(N), int(D), min(n, int(N)))
        for N, D in zip(qdf["총수량"], qdf["불량수량"])
    ])
    rej = 1.0 - pa

    # Expected counts
    exp_rej_all = float(rej.sum())
    exp_rej_ooc = float(rej[qdf["laney_ooc"] == 1].sum())
    exp_pass_ooc = float(pa[qdf["laney_ooc"] == 1].sum())
    exp_rej_norm = float(rej[qdf["laney_ooc"] == 0].sum())

    # Worst lot (#64, 3685 PPM) exact acceptance prob
    r64 = qdf[qdf["batch_idx"] == 64].iloc[0]
    pa_64 = float(stats.hypergeom.cdf(c, int(r64["총수량"]), int(r64["불량수량"]), n))
    # 6/14 (#109, 1990 PPM)
    r109 = qdf[qdf["batch_idx"] == 109].iloc[0]
    pa_109 = float(stats.hypergeom.cdf(c, int(r109["총수량"]), int(r109["불량수량"]), n))

    # Rectifying inspection (선별형): rejected lots undergo 100% screening (0 defects leave)
    N_arr = qdf["총수량"].values.astype(float)
    D_arr = qdf["불량수량"].values.astype(float)
    exp_out_defects = float(np.sum(pa * D_arr * (N_arr - n) / N_arr))
    aoq_ppm = exp_out_defects / total_N * 1e6
    defect_reduction_pct = (1.0 - exp_out_defects / total_D) * 100.0

    # ATI (Average Total Inspection): n + (1 - Pa)*(N - n)
    exp_inspected = float(np.sum(n + rej * (N_arr - n)))
    ati_pct = exp_inspected / total_N * 100.0

    print(f"\n[{name}] — {desc}")
    print(f"  최악 로트 #64(3,685 PPM) 합격(놓침) 확률: {pa_64*100:5.1f}%  |  #109(1,990 PPM) 놓침 확률: {pa_109*100:5.1f}%")
    print(f"  사고 로트 8개 중 기대 적발: {exp_rej_ooc:4.2f} / 8개 ({exp_rej_ooc/8*100:5.1f}% 적발, {exp_pass_ooc:4.2f}개 통과!)")
    print(f"  정상 로트 128개 중 기대 오불합격(생산자 위험): {exp_rej_norm:5.2f} / 128개 ({exp_rej_norm/128*100:4.1f}%)")
    print(f"  선별형 출하 후 평균 불량률(AOQ): {p_bar*1e6:.1f} -> {aoq_ppm:.1f} PPM (불량 {defect_reduction_pct:.1f}% 감소) | 총검사율(ATI): {ati_pct:.1f}%")

    plan_results.append({
        "name": name, "n": n, "c": c, "desc": desc,
        "pa_64": round(pa_64 * 100, 1),
        "pa_109": round(pa_109 * 100, 1),
        "catch_ooc_n": round(exp_rej_ooc, 2),
        "catch_ooc_pct": round(exp_rej_ooc / 8 * 100, 1),
        "false_rej_norm_n": round(exp_rej_norm, 2),
        "false_rej_norm_pct": round(exp_rej_norm / 128 * 100, 1),
        "aoq_ppm": round(aoq_ppm, 1),
        "defect_red_pct": round(defect_reduction_pct, 1),
        "ati_pct": round(ati_pct, 1),
    })

# Required sample size (c=0) to achieve 90% detection (beta=10%) at key PPM levels
print("\n=== 2. REQUIRED SAMPLE SIZE (c=0, 90% 적발 / 소비자 위험 β=10%) ===")
for lbl, ppm in [
    ("최악 사고 #64 (3,685 PPM)", 3685.1),
    ("연속 사고 #109 (1,990 PPM)", 1990.4),
    ("단발 사고 #58 (1,092 PPM)", 1091.9),
    ("전체 평균 (336 PPM)", 335.7),
]:
    p = ppm / 1e6
    n_req = int(np.ceil(np.log(0.10) / np.log(1.0 - p)))
    print(f"  {lbl:28s} -> 최소 필요 샘플 수 n = {n_req:,}개 (c=0)")

# Detailed per-lot acceptance probs for the 8 Laney OOC lots
print("\n=== 3. 8 LANEY OOC LOTS DETAIL ===")
ooc_detail = []
for _, r in ooc_lots.iterrows():
    N, D = int(r["총수량"]), int(r["불량수량"])
    pa100 = float(stats.hypergeom.cdf(0, N, D, 100)) * 100
    pa500_1 = float(stats.hypergeom.cdf(1, N, D, 500)) * 100
    pa500_0 = float(stats.hypergeom.cdf(0, N, D, 500)) * 100
    print(f"  #{int(r['batch_idx']):3d} ({r['작업일_dt'].strftime('%m-%d')}) N={N:6,d} D={D:3d} ({r['ppm']:6.1f} PPM) | 통과확률: n100c0={pa100:5.1f}%, n500c1={pa500_1:5.1f}%, n500c0={pa500_0:5.1f}%")
    ooc_detail.append({
        "idx": int(r["batch_idx"]), "date": r["작업일_dt"].strftime("%m-%d"),
        "N": N, "D": D, "ppm": round(float(r["ppm"]), 1),
        "pa100": round(pa100, 1), "pa500_1": round(pa500_1, 1), "pa500_0": round(pa500_0, 1),
    })

# Build smooth OC curves (0 to 5,000 PPM, step 100 PPM) using Binomial (N=45,000 approx exact)
ppm_grid = np.arange(0, 5100, 100)
oc_curves = {}
for name, n, c, _ in plans[:4]:
    p_grid = ppm_grid / 1e6
    pa_grid = stats.binom.cdf(c, n, p_grid) * 100.0
    oc_curves[name] = [round(float(v), 2) for v in pa_grid]

payload = {
    "incoming_ppm": round(float(p_bar * 1e6), 1),
    "ppm_grid": [int(v) for v in ppm_grid],
    "oc_curves": oc_curves,
    "plans": plan_results,
    "ooc_detail": ooc_detail,
}
out_json = OUT / "report" / "part2_sampling_payload.json"
out_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved: {out_json}")
