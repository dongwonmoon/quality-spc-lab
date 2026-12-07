from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

print("=" * 70)
print("1. 열처리_품질데이터.xlsx 점검")
print("=" * 70)
qdf = pd.read_excel(RAW / "열처리_품질데이터.xlsx")
print(f"shape: {qdf.shape}")
print(f"columns: {list(qdf.columns)}")
print("공정명:", qdf["공정명"].unique().tolist(), "| 설비명:", qdf["설비명"].unique().tolist())
print("배정번호 unique:", qdf["배정번호"].nunique(), "| 중복:", qdf["배정번호"].duplicated().sum())
print("양품+불량==총수량 일치:", int((qdf["양품수량"] + qdf["불량수량"] == qdf["총수량"]).sum()), "/", len(qdf))
qdf["작업일_dt"] = pd.to_datetime(qdf["작업일"])
print(f"작업일 범위: {qdf['작업일_dt'].min()} ~ {qdf['작업일_dt'].max()}")

qdf["p"] = qdf["불량수량"] / qdf["총수량"]
qdf["ppm"] = qdf["p"] * 1e6
print("\n[총수량 / 불량수량 / 불량률(PPM) 요약]")
print(qdf[["총수량", "불량수량", "ppm"]].describe(percentiles=[0.1, 0.25, 0.5, 0.75, 0.9, 0.95]).round(2))
print(f"불량 0건 배치 수: {(qdf['불량수량'] == 0).sum()} / {len(qdf)}")
print(f"전체 풀링 불량률 p_bar: {qdf['불량수량'].sum() / qdf['총수량'].sum():.6f} ({qdf['불량수량'].sum() / qdf['총수량'].sum() * 1e6:.1f} PPM)")

# 전통적 p관리도 vs Laney p' 1차 진단
p_bar = qdf["불량수량"].sum() / qdf["총수량"].sum()
se_i = np.sqrt(p_bar * (1 - p_bar) / qdf["총수량"])
z_i = (qdf["p"] - p_bar) / se_i
ucl_trad = p_bar + 3 * se_i
lcl_trad = np.maximum(0.0, p_bar - 3 * se_i)
ooc_trad = (qdf["p"] > ucl_trad) | (qdf["p"] < lcl_trad)

mr_z = np.abs(np.diff(z_i))
sigma_z = mr_z.mean() / 1.128
ucl_laney = p_bar + 3 * se_i * sigma_z
lcl_laney = np.maximum(0.0, p_bar - 3 * se_i * sigma_z)
ooc_laney = (qdf["p"] > ucl_laney) | (qdf["p"] < lcl_laney)

print("\n[계수형 관리도 1차 진단: 전통적 p관리도 vs Laney p' 관리도]")
print(f"전통적 p관리도 이탈 배치: {ooc_trad.sum()} / {len(qdf)} ({ooc_trad.mean()*100:.1f}%) "
      f"[상한 초과 {(qdf['p'] > ucl_trad).sum()}, 하한 미만 {(qdf['p'] < lcl_trad).sum()}]")
print(f"Laney 과산포 계수 sigma_z = {sigma_z:.3f} (1.0이면 이항분포 가정 부합, >1이면 과산포)")
print(f"Laney p' 관리도 이탈 배치: {ooc_laney.sum()} / {len(qdf)} ({ooc_laney.mean()*100:.1f}%) "
      f"[상한 초과 {(qdf['p'] > ucl_laney).sum()}, 하한 미만 {(qdf['p'] < lcl_laney).sum()}]")

print("\n" + "=" * 70)
print("2. train.csv 정체 확인")
print("=" * 70)
tdf = pd.read_csv(RAW / "train.csv", encoding="cp949")
idx_col = tdf.columns[0]
print(f"shape: {tdf.shape}, first col name: {repr(idx_col)}")
print(f"first col range: {tdf[idx_col].min()} ~ {tdf[idx_col].max()}, unique: {tdf[idx_col].nunique()}")
print("불량단계 분포:\n", tdf["불량단계"].value_counts())

# 인덱스 매칭 가능 여부 확인 (0..135 가정)
if tdf[idx_col].max() < len(qdf):
    matched = qdf.iloc[tdf[idx_col].values].copy()
    matched["불량단계"] = tdf["불량단계"].values
    print("\n[train.csv 첫 컬럼을 qdf 행 인덱스로 매핑했을 때 불량단계별 PPM 범위]")
    print(matched.groupby("불량단계")[["총수량", "불량수량", "ppm"]].agg(["count", "min", "median", "max"]).round(2))

print("\n" + "=" * 70)
print("3. data.csv vs 품질전처리후데이터.csv 점검 (294만 행)")
print("=" * 70)
raw_df = pd.read_csv(RAW / "data.csv", encoding="cp949")
prep_df = pd.read_csv(RAW / "품질전처리후데이터.csv", encoding="cp949")
print(f"data.csv shape: {raw_df.shape}")
print(f"품질전처리후데이터.csv shape: {prep_df.shape}")

raw_lots = set(raw_df["배정번호"].dropna().astype(int).unique())
q_lots = set(qdf["배정번호"].dropna().astype(int).unique())
print(f"\n배정번호 unique — data.csv: {len(raw_lots)}, 품질xlsx: {len(q_lots)}")
print(f"교집합: {len(raw_lots & q_lots)} | xlsx에만 있음: {len(q_lots - raw_lots)} | data.csv에만 있음: {len(raw_lots - q_lots)}")

# 결측치 비교
na_raw = raw_df.isna().sum()
na_prep = prep_df.isna().sum()
na_tbl = pd.DataFrame({
    "raw_na": na_raw,
    "raw_na_%": (na_raw / len(raw_df) * 100).round(3),
    "prep_na": na_prep,
    "diff_cells": (raw_df != prep_df).sum() - (raw_df.isna() & prep_df.isna()).sum(),
})
print("\n[결측치 및 전처리 변경 셀 수 비교]")
print(na_tbl[na_tbl["raw_na"] > 0].to_string())
print(f"전체 컬럼 중 결측 없는 컬럼 수 (raw): {(na_raw == 0).sum()} / {len(na_raw)}")

# 시간 간격 & 배치당 행 수
ts = pd.to_datetime(raw_df["TAG_MIN"])
dt_sec = ts.diff().dt.total_seconds().dropna()
print("\n[TAG_MIN 시간 간격(초) 분포]")
print(f"<=0초(중복/역전): {(dt_sec <= 0).sum():,} | 1초: {(dt_sec == 1).sum():,} ({(dt_sec == 1).mean()*100:.2f}%) | "
      f"2~5초: {((dt_sec >= 2) & (dt_sec <= 5)).sum():,} | >60초(구간 단절): {(dt_sec > 60).sum():,}")

lot_counts = raw_df.groupby("배정번호").size()
print("\n[배치당 센서 행 수 요약]")
print(lot_counts.describe(percentiles=[0.1, 0.25, 0.5, 0.75, 0.9]).round(1))

# 핵심 공정 변수 기초 통계 + lag-1 자기상관 + raw vs prep 표준편차 비교
key_cols = [
    "건조로 온도 1 Zone",
    "건조로 온도 2 Zone",
    "소입로 온도 1 Zone",
    "소입로 온도 2 Zone",
    "소입로 온도 3 Zone",
    "소입로 온도 4 Zone",
    "소입로 CP 값",
    "소입1존 OP",
    "솔트조 온도 1 Zone",
    "솔트조 온도 2 Zone",
]
stats_rows = []
for col in key_cols:
    s_raw = raw_df[col].dropna()
    s_prep = prep_df[col].dropna()
    ac1 = s_raw.autocorr(lag=1)
    ac60 = s_raw.autocorr(lag=60)
    stats_rows.append({
        "변수": col,
        "raw_mean": round(s_raw.mean(), 3),
        "raw_std": round(s_raw.std(), 4),
        "prep_std": round(s_prep.std(), 4),
        "min": round(s_raw.min(), 3),
        "p01": round(s_raw.quantile(0.01), 3),
        "p99": round(s_raw.quantile(0.99), 3),
        "max": round(s_raw.max(), 3),
        "lag1_acf": round(ac1, 4),
        "lag60_acf": round(ac60, 4),
    })
print("\n[핵심 공정 변수 분포 및 자기상관 (lag=1초, 60초)]")
print(pd.DataFrame(stats_rows).to_string(index=False))
