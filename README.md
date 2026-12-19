# quality-spc-lab

교과서 품질관리(SPC)·공정능력·샘플링·조기경보 기준이 실제 제조 데이터에서 어디서 깨지고, 현장에서 쓸 수 있게 어떻게 교정·재정의해야 하는지 검증하는 실험 저장소입니다.

## 원칙
- **단일 공정 심화:** 새 데이터를 얕게 훑기보다, 실제 자동차 안전부품 연속 염욕 열처리 데이터셋(KAMP, 7개월 · 136로트 · 612만 개 · 1초 센서 294만 행) 하나를 끝까지 파고든다.
- **작은 질문 1개 = 완결된 리포트 1편:** 모든 분석은 재현 가능한 코드와 인터랙티브 시각 자료로 닫는다.
- **정직한 경계 선언:** 원본 데이터는 재배포하지 않으며, 모든 결과에 **가정, 과적합 위험, 실패 조건, 데이터 한계**를 함께 남긴다.

## 프로젝트 아크 (`01 → 02 → 03`)

| 에피소드 | 핵심 질문 | 핵심 결론 | 산출물 |
|---|---|---|---|
| **01.** [`01-heat-treatment-spc`](./01-heat-treatment-spc/README.md) | 교과서 SPC(전통 `p`, 1초 I-MR, 단기 $C_p$)가 현장에서 어디서 깨지는가? | 과산포(30.1% 이탈) → **Laney $p'$**(5.9%, 8건 정제), 1초 자기상관(84.9% 오경보, $C_p$ 18.2배 착시) → **5분 점추출 I-MR**(4.0%) | [진단서](./01-heat-treatment-spc/report/REPORT.md) |
| **02.** [`02-capability-and-sampling`](./02-capability-and-sampling/README.md) | 비정규 $P_{pk}$ 착시와 사후 샘플링 검사의 실제 방어력은? | 고첨도 PID 분포에서 정규 $P_{pk}$가 이탈률 **40~187배 과소예측** (ISO 22514로 보정), `n=100, c=0` 사후 샘플링은 최악 로트 `#64` **69.0% 통과** | [검증서](./02-capability-and-sampling/report/REPORT.md) |
| **03.** [`03-time-alignment-and-early-warning`](./03-time-alignment-and-early-warning/README.md) | 2시간 연속 라인의 80분 시차를 복원하면 입구 센서로 대형 사고를 미리 차단할 수 있는가? | `소입로 → 건조로 +76~77분` 복원, 빈 컨베이어(93.4% 일상)·`-80분` 정렬 상관 복원(`+0.067→+0.248`). 단, `Phase I→II` 13개 규칙 모두 **목표 구역 진입 실패**(`1~2월 ±3σ` 로트 오경보 97~99%, 확률 누적 `1−0.96^72=94.7%`) → **이중 알람 계층 + 4M 데이터 보강** 제안 | [검증서](./03-time-alignment-and-early-warning/report/REPORT.md) · [탐색기](./03-time-alignment-and-early-warning/report/03_interactive_explorer.html) |

## 핵심 결과 미리보기 (Episode 3)
> **인터랙티브 리포트 전체 보기 (GitHub Pages):** https://dongwonmoon.github.io/quality-spc-lab/ *(Settings → Pages에서 `main / (root)` 활성화 시 전체 HTML 차트 즉시 열람)*

![-80분 시간 정렬 및 136개 로트 빈 컨베이어 검증](./03-time-alignment-and-early-warning/report/assets/01_alignment_136lots.png)

![Phase I → Phase II 실시간 관리도 13개 규칙 성적표](./03-time-alignment-and-early-warning/report/assets/02_phase1_phase2_tradeoff.png)

## 저장소 구조
```text
quality-spc-lab/
├── index.html                            # GitHub Pages 인터랙티브 리포트 갤러리
├── 01-heat-treatment-spc/                # 1편: Laney p', 1초 자기상관 SPC 교정 (완료)
├── 02-capability-and-sampling/           # 2편: ISO 22514 비모수 Ppk, 초기하 OC곡선 백테스트 (완료)
├── 03-time-alignment-and-early-warning/  # 3편: 80분 시차 복원, 빈 컨베이어, Phase I→II 성적표 (완료)
├── shared/                               # 공용 Catppuccin Frappé HTML 차트 템플릿 & 빌더
├── pyproject.toml                        # Python 환경 정의 (uv)
└── uv.lock
```

## 빠른 재현
KAMP 포털에서 내려받은 원본 데이터를 `01-heat-treatment-spc/data/raw/`에 배치한 뒤 실행합니다.

```bash
uv sync
# 3편 재현 (1·2편 명령은 각 폴더 README 참조)
uv run python 03-time-alignment-and-early-warning/src/01_time_alignment_and_empty_conveyor.py
uv run python 03-time-alignment-and-early-warning/src/02_phase1_phase2_backtest.py
uv run python 03-time-alignment-and-early-warning/src/03_build_charts.py
```
