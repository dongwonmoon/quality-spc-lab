# quality-spc-lab

교과서 품질관리(SPC)·공정능력·의사결정 기준이 실제 제조 데이터에서 어디서 깨지고, 현장에서 쓸 수 있게 어떻게 보정해야 하는지 검증하는 실험 저장소입니다.

## 원칙
- 각 프로젝트는 **작은 질문 1개 = 완결된 리포트 1편** 단위로 닫습니다.
- 원본 데이터는 재배포하지 않으며, 출처와 재현 절차만 기록합니다.
- 모든 분석에서 **가정, 실패 조건, 한계**를 결과와 함께 남깁니다.

## 프로젝트 목록
1. [`01-heat-treatment-spc`](./01-heat-treatment-spc/README.md) — KAMP 열처리 품질보증 데이터를 활용한 계수형(Laney $p'$)·계량형(1초 센서 자기상관 SPC) 함정 검증 및 모니터링 기준 설계 *(완료 · [진단서](./01-heat-treatment-spc/report/REPORT.md))*
2. [`02-capability-and-sampling`](./02-capability-and-sampling/README.md) — 동일 열처리 데이터 기반 비정규(고첨도) 공정능력($P_{pk}$) 착시 검증(ISO 22514 비교) 및 실제 136개 로트 계수형 샘플링(OC곡선·AOQ·ATI) 한계 백테스트 *(완료 · [검증서](./02-capability-and-sampling/report/REPORT.md))*
