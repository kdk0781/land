# RealDash v3.7.3 — LOCATION FINAL VALIDATION

## 적용 방법 (기존 저장소 삭제 금지)
이 ZIP은 v3.7.2 기반 **부분 업데이트(overlay)**입니다. 압축을 풀고 내부 파일과 폴더를 기존 `main` 루트에 동일한 경로로 덮어쓰세요. 폴더를 통째로 대체하거나 저장소를 삭제하지 마세요.

- 변경: location_hira.py, location_regional.py, location_checkpoint.py, js/location-ui.js, js/location.html, tests/test_location_final.py
- 기존 유지: ico/, location-data/, location-sources.json, data/ 및 실거래 21개월, 나머지 HTML/CSS/JS, 기존 GitHub Actions, API Secrets.
- 기존 Actions의 `hira-checkpoint-*` 아티팩트를 삭제하지 마세요. 의료 수집 및 전국 대조 작업은 기존 체크포인트 복구 절차를 사용합니다.
- 기존 의료 공개 허용 설정(`allowPublish: true`), 전국 원본 설정(`nationwide: true`)과 LOCATION_DATA_KEY가 정상적으로 설정되어 있어야 합니다. 키를 파일에 기록하지 마세요.

## 실행 방법
1. GitHub에 파일을 업로드하고 main에 커밋합니다.
2. Actions → RealDash — LOCATION GUARD → Run workflow → main.
3. operation: location-repair / budget: 0 (의료만 점검) / medical_pages: 200 (기본) 또는 API 쿼터 여유가 있을 때 300.
4. Restore HIRA page checkpoint 로그에서 기존 아티팩트 복구를 확인합니다.
5. Collect and verify independent location data 로그에서 HIRA national audit 및 누적 건수를 확인합니다.
6. 시간/호출 한도 중단 또는 일시적 API 오류가 나타나면, 백업 단계 완료 후 동일한 location-repair를 실행하세요. 지역별 수집 체크포인트와 별도 전국 대조 체크포인트를 이어받습니다.
7. 성공 시 기존 배포 워크플로가 자동 요청됩니다. 완료 후 SMART LOCATION → LOCATION GUARD와 location-data/manifest.json 확인.
8. 별도로 기존 DATA GUARD를 열어 실거래 수집/검증 상태를 확인하세요. 실거래 복구는 이 업데이트의 직접 변경 사항이 아닙니다.

## 진단 및 공개 조건
240000을 포함한 지역 코드의 빈 응답은 명시적 무자료 응답(03 또는 정상 응답 totalCount=0)이 확인된 경우만 후보로 분류합니다. 지역 코드 변경 여부를 단정하지 않으며, 임의 신규 코드 치환이나 오류 무시를 하지 않습니다.

- 나머지 모든 지역의 검증된 페이지가 완전해야 합니다.
- 전국 API의 현재 총 건수와 지역별 고유 ID 수가 일치해야 합니다(79,910건은 이전 실행 기준이며 고정값이 아닙니다).
- 독립 전국 API 페이지의 모든 기관 ID를 대조해 누락·초과·중복이 없는지 확인합니다.
- 전국 대조 후 전체 지역의 첫 페이지와 총건수, 빈 응답 코드를 다시 확인합니다.
- 무자료 후보에 이전 유효 수집 기록이 존재하는 경우 자동으로 무자료 확정하지 않습니다.
- 원본 불일치 시 공개 보류, 기존 정상 자료 유지. 동일 건수 ID 불일치에서 초과 기관 ID가 있는 지역만 다시 수집 대상으로 지정합니다.
- 전체 수집 건수와 유효 좌표 건수는 다를 수 있습니다. 좌표 제외가 있을 때 100% 공개로 표시하지 않습니다.
- API 응답 및 원본 건수가 바뀔 경우 재검증합니다. 실제 신규 코드로 인해 지역별 합계가 부족하면 공개를 중단합니다. 새 코드 발견/매핑은 이 패치가 자동 추정하지 않습니다.
- 기존 지역별 체크포인트 유지 정책(3일 이내이고 원본 첫 페이지와 건수 일치 시 재사용)은 그대로 적용합니다. 오래되거나 변경된 체크포인트는 이전 세대 보존 후 다시 수집합니다.
- 전국 대조가 반복 타임아웃이면 페이지 크기를 단계적으로 줄여 다시 시도합니다. 다른 페이지 크기의 기존 대조 세대는 이전 세대로 보관하고 지역별 수집 자료는 그대로 둡니다.

### 최종 확인 항목 (location-data/manifest.json)
| 항목 | 기대 상태 |
|---|---|
| status.medical | ok (좌표 등 제외가 있으면 partial 또는 실패) |
| diagnostics.medical.code | ok |
| diagnostics.medical.completedRegions | 17 |
| diagnostics.medical.expectedRegions | 17 |
| diagnostics.medical.nationalIdentityMatch | true (무자료 코드 검증 경로) |
| diagnostics.medical.resolvedEmptyRegions | ["240000"] (해당 코드가 실제 무자료로 계속 응답하는 경우) |
| diagnostics.medical.missingRecords / unexpectedRecords / duplicateRecords | 각각 0 |
| diagnostics.medical.checkpointOnly | false |
| diagnostics.medical.validRecords / expectedRecords | 실제 최신 전국 API 기준 동일해야 전체 공개 100% |
| sources.medical.count | 유효 공개 레코드 수 |

실제 API와 배포는 사용자 저장소와 키에서 실행되어야 합니다. 로컬 테스트는 가상 XML과 체크포인트를 사용하며 실데이터 수집 완료를 의미하지 않습니다.
