# 01. 열처리 공정 SPC 진단 및 모니터링 기준 검증

## 우산 주제
교과서 품질관리 기준(관리도·공정능력)이 실제 제조 데이터에서 어디서 깨지고, 어떻게 보정해야 현장에서 쓸 수 있는가?

## 데이터 출처
- **KAMP (인공지능 중소벤처 제조 플랫폼)** — `열처리 품질보증 AI 데이터셋`
- 원본 파일은 `.gitignore` 처리되어 저장소에 포함하지 않습니다. KAMP 포털에서 내려받아 `data/raw/`에 배치하면 재현할 수 있습니다.
- 구성 파일:
  - `data.csv` (약 294만 행, 21열, 2022-01-03 ~ 2022-07-19, 약 1초 간격 공정 센서)
  - `품질전처리후데이터.csv` (동일 크기, 결측치 대체 버전)
  - `열처리_품질데이터.xlsx` (136개 배치별 양품/불량/총수량, 설비: `열처리 염욕_1`)
  - `train.csv` (108개 배치별 공정 변수 평균·표준편차 및 `불량단계` 라벨)

## 1편 핵심 질문
1. **계수형 관리도(품질 결과):** 배치 크기($n$)가 9천~10.5만 개로 크고 들쭉날쭉한 초저불량률(PPM대) 데이터에 전통적 $p$ 관리도를 그대로 적용하면 어떤 문제가 생기는가? (과산포 여부 확인 및 Laney $p'$ 등 대안 비교)
2. **계량형 관리도(공정 센서):** 1초 단위 연속 로(Furnace) 온도·CP·OP 데이터에 교과서 I-MR / Xbar-R 관리도를 그대로 적용할 때 자기상관·배치 간 변동으로 오경보가 얼마나 발생하는가? 또, 단순 평균 대체(`품질전처리후데이터.csv`)가 산포와 관리한계를 얼마나 왜곡하는가?
3. **공정 이상 ↔ 불량 배치 연결:** 실제 불량률이 튄 배치는 배치 전체 평균·표준편차만 볼 때보다, 배치 내부의 시계열 관리도 이탈을 볼 때 더 잘 포착되는가?

## 1편 종료선 (Definition of Done)
- [x] 위 세 질문에 대한 수치·차트 검증 완료 (`src/01_eda.py` ~ `src/07_step5_chart.py`)
- [x] `report/REPORT.md`에 1~2페이지 분량의 **열처리 공정 품질 진단 및 모니터링 기준서** 작성 완료

## 주요 결과 요약
자세한 수치·검증 근거와 현장 모니터링 SOP는 [report/REPORT.md](report/REPORT.md)에 정리되어 있습니다.

1. **계수형 SPC (`src/02_p_chart.py`):** 과산포($\sigma_z = 2.73$)로 전통 $p$관리도 30.1%(41/136) 이탈 → **Laney $p'$** 적용 시 5.9%(8/136)로 정제, 4/18·6/13~15 연속 사고 군집 분리.
2. **계량형 SPC & $C_p$ 왜곡 (`src/03_process_anatomy.py`, `src/06_spc_design_and_eval.py`):** 1초 원시 I-MR은 강한 자기상관($\text{ACF}_1 = 0.996$)으로 정상 배치 84.9% 오경보 및 단기 $C_p$ 18.2배 과대착시 → **5분 간격 점추출 I-MR**로 오경보 4.0% 절감 및 실제 산포 보존(15분 블록평균은 열주기 파동을 뭉개 산포 40% 소실).
3. **공정-품질 연결 및 교란 검증 (`src/04_prep_and_anomaly_diagnosis.py`, `src/06_spc_design_and_eval.py`):** 3~6월 조업 구간과 배치 길이 효과를 통제하면 소입로 산포 상관은 소멸($p > 0.31$)하고, 원시 파형상 최악 불량(`#64`)과 정상(`#99`)이 유사한 25분 파동을 보임. 반면 **건조로 2존 변동폭(`P99−P01`)**은 동일 구간 내에서도 유의한 상관 유지($\rho = +0.358, p = 0.0003$).

## 재현 방법
```bash
uv sync
uv run python 01-heat-treatment-spc/src/01_eda.py
uv run python 01-heat-treatment-spc/src/02_p_chart.py
uv run python 01-heat-treatment-spc/src/03_process_anatomy.py
uv run python 01-heat-treatment-spc/src/04_prep_and_anomaly_diagnosis.py
uv run python 01-heat-treatment-spc/src/05_signal_chart.py
uv run python 01-heat-treatment-spc/src/06_spc_design_and_eval.py
uv run python 01-heat-treatment-spc/src/07_step5_chart.py
```
