# RealDash v2.3 — AUTO REPAIR
기존 v2.1 Live Update + v2.2 LAND SIGNAL / DATA GUARD 전용 덮어쓰기 패치입니다. 전체 사이트 백업본이 아닙니다.

## 적용
1. 현재 GitHub main 저장소를 먼저 ZIP으로 백업합니다.
2. 이 ZIP을 압축 해제하고 내부 경로 그대로 저장소 루트에 덮어씌웁니다.
3. 숨김 폴더 **.github/workflows/data_pipeline.yml**도 반드시 적용합니다. GitHub 웹 업로드가 숨김 폴더를 누락하면 기존 Workflow 파일을 열어 편집하거나 GitHub Desktop에서 Push합니다.
4. 기존 data/, manifest.json, collection_status.json, districts.json, index.html, CSS 및 LAND SIGNAL의 기존 코드는 삭제/덮어쓰기 하지 않습니다.
5. Settings > Pages > Build and deployment > Source가 GitHub Actions인지 확인합니다. 기존 MOLIT_SERVICE_KEY Repository Secret은 그대로 유지합니다.
6. Actions > RealDash — Collect and Deploy > Run workflow > operation: repair > from_month / to_month 모두 공란 > Run workflow. 202605~현재월의 국토부 API 월 파일 및 누락 월을 검사합니다. 특정 기간만 필요하면 from_month=202605, to_month=202612처럼 입력합니다.
7. build, deploy, collection-report 및 https://kdk0781.github.io/land/js/signal.html 의 DATA GUARD에서 확인합니다.

## 실행 모드
- repair: 빈 기간이면 2026년 5월~현재의 모든 미해결 지역/서비스를 복구합니다. 완료된 지역은 호출하지 않습니다. 이미 모두 성공했으면 API 호출 없이 성공 종료합니다.
- backfill: 기존 API 월은 누락만 복구, 없는 월은 전체 수집. 기존 CSV/legacy 월을 명시적으로 지정했을 때만 매매+전세가 전부 성공하면 교체합니다.
- collect: 현재월과 직전월 정밀 갱신. 기존 데이터 변경 신고 및 계약 취소 등을 계속 반영합니다. 기간 지정 가능.
- fast: 현재월 매매 갱신. 전세 기존 데이터와 미해결 플래그를 유지합니다.
- check-api: 기존 비밀키를 이용한 샘플 인증 확인.
- deploy: API 없이 기존 검증 파일 배포.
- 자동 스케줄: 기존 매시간 17분 매매 유지. 매일 03:43 KST에 최근 2개월 갱신 + 과거 미해결 지역 복구, 최근월 실패 지역에 대한 선택 재시도. GitHub 실행 시각은 지연될 수 있습니다.

## 저장 및 안전장치
- 매매/전세 각각 독립 요청 및 성공 시각·미해결 플래그 기록. 거래 0건인 유효한 응답도 정상 처리.
- 실패한 서비스의 기존 거래 및 매칭 전세값 유지. rent-only 작업은 매매 API를 재요청하지 않음.
- 성공한 전세 API의 단지·면적별 보증금 집계(rentStats)를 월별 JSON의 districtSlices에 저장. 후속 매매 갱신에 재사용. 전세 개별 내역이 아닌 기존 UI의 매칭 집계 방식 유지.
- coverage.fresh/rentFresh = 미해결 제외 성공 지역 수; available/rentAvailable = 과거 성공 자료 보유 지역 수; pendingTrade/pendingRent = 재수집 지역 코드.
- 이전 버전의 월별 파일은 상세 실패 플래그가 없으므로 마지막 수집 로그, 지역별 성공 시각 및 기존 집계로 후보를 추정합니다. 정확한 로그가 없는 과거 월에서는 안전을 위해 일부 성공 지역도 초기 1회 재확인될 수 있습니다. 이후에는 저장된 정확한 플래그를 사용합니다.
- API 오류/429/인증 제한 시 해당 서비스 중단, 실행당 호출 상한 fast 매매 350 / 기타 매매 1000, 전세 1300. 기존 하루 단위 제공처 쿼터는 별도이며 반복 실행 전 확인하세요. 정기 실행에서 미완료 작업 순환 재시도.
- 기존 건수 20% 초과 급감(기준 10건 이상) 또는 갑작스러운 0건 응답은 안전을 위해 이전 값을 보존하고 실패로 남깁니다. 실제 대규모 정정이면 관리자 검토가 필요할 수 있습니다.
- 부분 성공도 검증된 데이터 배포 후 수집 결과는 실패/부분 성공으로 표시합니다. 강제로 녹색 상태로 만들지 않습니다.
- 자동 복구 대상은 202605부터이며 이전 legacy 자료는 별도 backfill이 필요합니다. 100%는 설정된 대상 지역 API 쿼리 성공률이며 미신고/정정/취소, 단지 매칭되지 않은 전세 거래의 완전성까지 보장하지 않습니다. 실제 API 키의 이용 승인과 쿼터는 GitHub에서 실행 후 확인해야 합니다.

## 검증
- Python unittest 19개 통과 (실패 지역만 재요청, 매매/전세 독립성, 실패 시 기존 보존, 0건 지역, 100% 이후 API 호출 없음 포함).
- 기존 로컬 266,003행 테스트 자료 manifest 검증 및 프런트엔드·LAND SIGNAL 테스트 통과.
- 실제 귀하의 현재 GitHub 월 파일은 ZIP에 포함하지 않습니다. 운영 API 및 배포 결과는 적용 후 repair 실행으로 확인합니다.
