# 02. 비정규 공정능력($P_{pk}$) 착시 및 PPM대 샘플링 검사 한계 검증

## 우산 주제
1편과 동일한 KAMP 열처리 데이터를 이어서 활용하여, **① PID 제어가 만든 비정규(고첨도) 분포에서 교과서 정규 $P_{pk}$가 어떻게 거짓 합격을 내는지**와 **② 초저불량률(PPM대) 실제 로트에서 사후 샘플링 검사가 왜 무력한지**를 숫자와 차트로 검증한다.

## 데이터 출처
- 1편(`01-heat-treatment-spc/data/raw/`)의 **KAMP 열처리 품질보증 AI 데이터셋**을 그대로 재사용한다.
  - Part 1: `data.csv` (1초 공정 센서 2,939,722행 → 5분 간격 점추출 약 9,800행)
  - Part 2: `열처리_품질데이터.xlsx` (136개 실제 로트, 총 6,123,729개, 불량 2,056개)

## 2편 핵심 질문
1. **비정규 공정능력 ($P_{pk}$):** 좌우대칭처럼 보이는 PID 제어 센서 데이터에 교과서 정규 $P_{pk}$를 적용하면 실제 공차 이탈률을 얼마나 과소예측하며, ISO 22514 백분위수 기반 비모수 $P_{pk}$는 어디까지 보정할 수 있는가? *(예시 공차 기반 방법론 검증)*
2. **계수형 샘플링 검사 (OC곡선 · AOQ · ATI):** 실제 136개 로트(`평균 335.7 PPM`, 최악 `#64` `3,685 PPM`)에 현장 관행(`n=100, c=0`)과 KS Q ISO 2859-1 기준을 적용하면, 1편에서 찾아낸 사고 로트 8개를 실제로 몇 %나 잡아내고 정상 로트는 몇 %나 억울하게 불합격시키는가?

## 2편 종료선 (Definition of Done)
- [x] Part 1 정규성 검정(Anderson-Darling / Shapiro-Wilk) 및 정규 vs ISO 22514 비모수 $P_{pk}$ 비교 완료 (`src/01_normality_and_cpk.py`, `src/02_normality_chart.py`)
- [x] Part 2 실제 136개 로트 정확한 초기하분포 백테스트 및 OC곡선·트레이드오프 시각화 완료 (`src/03_sampling_oc_analysis.py`, `src/04_sampling_chart.py`)
- [x] `report/REPORT.md`에 경계 선언(예시 공차 방법론 검증 vs 실측 제품 결과 백테스트)과 한계를 명시한 완결 리포트 작성 완료

## 주요 결과 요약
자세한 수치·검증 근거와 한계는 [report/REPORT.md](report/REPORT.md)에 정리되어 있습니다.

1. **고첨도 비정규 $P_{pk}$ 착시 (`src/01_normality_and_cpk.py`):** `건조로 2존(100±1.5°C)`과 `소입로 2존(860±2.0°C)`은 좌우대칭처럼 보이나 초과 첨도 `+6.5 ~ +7.1`의 두꺼운 꼬리 분포를 형성한다. 교과서 정규 $P_{pk}$(`1.35`, `1.19`)는 실제 이탈률을 각각 **187.4배, 40.4배 과소예측**하며, ISO 22514 비모수 $P_{pk}$(`0.83`, `0.68`)가 실측 환산치(`0.89`, `0.82`)에 가깝게 보정한다. 단, `소입로 CP`처럼 극단 정지값이 섞이면 비모수 공식도 무너지므로 이상치 분리가 선행되어야 한다.
2. **PPM대 계수형 샘플링 한계 (`src/03_sampling_oc_analysis.py`):** 현장 관행(`n=100, c=0`)과 ISO 보통검사(`n=500, c=1`)는 최악 사고 로트 `#64`(`3,685 PPM`)를 각각 **69.0%, 44.6% 확률로 통과**시키며 사고 8개 중 1.36~1.96개만 적발한다. 반대로 표본을 `500~1,250개(c=0)`로 늘리면 정상 로트 오불합격률 `12.5~27.3%`, 총검사율(ATI) `15.1~31.2%`로 비용·파괴검사 한계에 부딪힌다.

## 재현 방법
```bash
uv run python 02-capability-and-sampling/src/01_normality_and_cpk.py
uv run python 02-capability-and-sampling/src/02_normality_chart.py
uv run python 02-capability-and-sampling/src/03_sampling_oc_analysis.py
uv run python 02-capability-and-sampling/src/04_sampling_chart.py
```
