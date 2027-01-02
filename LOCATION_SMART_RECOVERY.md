# RealDash v3.7.4 LOCATION SMART RECOVERY

## 적용 범위
v3.7.3 위에 덮어쓰는 부분 업데이트입니다. 저장소 삭제 또는 폴더 전체 대체를 하지 마세요.
- 지역 코드 240000 타임아웃과 전국 ID 대조를 분리합니다.
- 첨부된 #16 체크포인트(기존 지역별 79,910건 / 409페이지, 전국 원본 52,000건 / 104페이지)의 스키마와 파일을 변경하지 않습니다.
- 같은 원본 총건수, 첫 페이지 ID 구성, 해시 및 기존 3일 이내 체크포인트 정책이 일치하면 전국 원본 105페이지부터 이어받습니다. API 총건수 또는 페이지 구성이 실제 변경되거나 체크포인트 만료/손상이 확인되면 기존 세대를 보존하고 재검증합니다.
- 500건 페이지가 타임아웃일 경우 해당 페이지를 100건 단위 하위 페이지로 재조회해 원래 페이지를 구성합니다. 기존 검증 페이지의 크기와 해시를 유지합니다.
- 전체 전국 ID 집합과 지역별 ID 집합이 정확하게 일치할 때만 지역 응답 실패와 전국 커버리지를 분리합니다. 타임아웃을 0건 또는 지역 API 복구 성공으로 취급하지 않습니다.
- 전국 결과에서 누락, 초과, 중복이 확인되거나 API 건수/페이지가 달라지면 새 자료 공개를 차단하고 기존 정상 스냅샷을 보존합니다.
- 의료 좌표 오류는 임의 좌표나 이름만으로 매칭하지 않습니다.

## 업로드 및 실행
1. ZIP 내부 파일을 기존 main 저장소의 같은 경로에 덮어쓰고 커밋합니다.
2. 기존 ico/, data/, location-data/, location-sources.json, Secrets, Actions, 기존 hira-checkpoint-* 아티팩트를 그대로 유지합니다. 이 ZIP에는 실거래나 의료 데이터를 넣지 않았습니다.
3. Actions → RealDash — LOCATION GUARD → Run workflow → main → operation: location-repair, budget: 0, medical_pages: 200.
4. Restore HIRA page checkpoint 단계에서 최신 아티팩트를 복원하는지 확인합니다. 16차 기준 104/160 페이지가 복원되어야 합니다.
5. Collect and verify independent location data 단계의 HIRA national audit 로그를 확인합니다.
6. 원본 검증 성공 시 기존 자동 저장·배포 절차가 동작합니다. 작업 시간/호출량 한도 또는 API 일시 오류 시 백업 완료 후 같은 옵션을 다시 실행합니다.

## 좌표 복구
16차 아티팩트의 지역별 원본에서 8개 기관의 lat/lon이 모두 빈 문자열이었습니다. 현재 원본에서는 위치를 확인할 수 없으므로 다음 순서로 확인합니다.
1. 동일 HIRA ID 및 같은 기관명의 전국 원본에 정상 좌표가 있는지 확인.
2. 해당 전국/지역 페이지를 재조회하고 총건수, 페이지 ID 구성, 동일 기관 ID 및 기관명이 모두 일치하는 경우 해당 원본의 좌표로 복구.
3. 원본 페이지에서 받은 공식 주소가 동일한 경우 선택적으로 VWorld 주소 대표점 조회. 기존 VWORLD_API_KEY secret 및 LOCATION_GEOCODE_ALLOWED=true variable가 설정되어 있을 때만 시도하며, 응답에 반환된 정제 주소와 공식 주소의 공백 제거 표기가 정확히 일치하는 경우만 사용합니다. 주소 대표점은 실제 출입구 위치를 의미하지 않습니다. 키/주소는 체크포인트 또는 로그에 저장하지 않습니다.
4. 확인할 수 없는 기관은 전국 ID 검증이 완전히 종료된 후 기관 명부에 별도 보존하고 지도/거리 계산에서는 제외합니다.
   - 전국 ID 집합 완전 일치, 누락·초과·중복 각각 0, 좌표 누락 100건 이하이면서 전국 API 기준 0.5% 이하인 경우만 제한적으로 이 공개 정책이 적용됩니다.
   - 좌표가 없는 기관을 포함한 전국 기관 수와 지도 가능 기관 수는 별개입니다. 예: 기관 79,910건 대조 완료 / 지도 가능 79,902건 / 위치 미확인 8건 / 좌표 검증률 99.99%.
   - 다른 의료 입력 자료나 실거래 검증에는 이 예외를 적용하지 않습니다.
   - 직접 응답 오류나 좌표 미확인 항목이 남으면 체크포인트를 consumed 처리하지 않아 다음 실행에서 재시도합니다.

## 최종 상태 해석
- `diagnostics.medical.nationalAuditRecords` = 현재 전국 API 기준 건수 / `nationalAuditPages` = `nationalAuditExpectedPages`
- `nationalIdentityMatch: true`, `nationalCoverageComplete: true`, `missingRecords: 0`, `unexpectedRecords: 0`, `duplicateRecords: 0`, `checkpointOnly: false`: 전국 기관 ID 완전 대조 성공.
- `completedRegions: 16`, `indirectCoverageRegions: ["240000"]`, `regionalErrors.240000.code: "timeout"`: 전국 ID는 검증되었으나 해당 지역의 직접 API 응답은 여전히 미확인. 17/17이라고 표기하지 않습니다.
- `resolvedEmptyRegions: ["240000"]`: 실제 명시적 무자료 응답이 확인되고 전국 ID 대조도 일치한 경우.
- `status.medical: "partial"` 및 `coordinateUnresolved > 0`: 전국 기관 명부는 완전 대조했으나 일부 좌표 미확인. `sources.medical.identityVerifiedRecords`는 명부 수, `sources.medical.count`는 지도 좌표 가능 수, `sources.medical.unlocatedInstitutions`는 미확인 명부입니다.
- `status.medical: "ok"` 및 `coordinateUnresolved: 0`: 지도 좌표 조건도 모두 충족. 지역 직접 응답 경고는 별도로 확인하세요.
- Actions 성공 여부와 지역 API 직접 응답의 정상 여부는 별개입니다. 대조 완료 후 좌표/지역 경고가 있으면 GitHub Actions 로그에도 경고를 표시합니다.

## 검증 내역
Python 회귀 테스트 32건 및 LOCATION 거리·점수 JS 테스트, JavaScript 문법 검증 통과.
실제 #16 체크포인트 복사본과 모의 API 응답으로 105페이지부터 160페이지까지 재현: 기존 지역/전국 페이지 원본 바이트 유지, 전국 79,910개 ID 일치, 중복·누락·초과 0, 좌표 누락 8개 분리 및 지도 79,902개 저장, 스테이징 통과.
이는 실제 API 응답이나 실제 배포의 성공을 보장하지 않습니다. 특히 나머지 27,910건은 모의 응답으로 검증했으며 실제 API에서 새로 대조해야 합니다.
