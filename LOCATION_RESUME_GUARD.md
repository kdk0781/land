# RealDash v3.7.5 — LOCATION RESUME GUARD

## 기존 main에 덮어쓰는 부분 업데이트
v3.7.4가 적용된 저장소 기준입니다. 저장소 파일을 전체 삭제하지 마세요.
이 패치는 기존 ico/, CSS, 다른 서비스 페이지, data/, location-data/, location-sources.json,
Secrets, 기존 의료 체크포인트 및 기존 수집·배포 워크플로우를 덮어쓰거나 삭제하지 않습니다.
ZIP 내부 경로 그대로 파일을 추가하거나 교체하고 main에 커밋합니다.
체크포인트 ZIP 자체를 저장소에 커밋할 필요가 없습니다.

## 실행
1. GitHub Pages Source는 GitHub Actions 설정 유지.
2. Actions → RealDash — LOCATION GUARD → Run workflow → main.
3. operation: location-repair / budget: 0 / medical_pages: 200.
   budget=0은 단지 주소 일괄 지오코딩을 하지 않는다는 의미로, 의료 좌표 복구와는 별도입니다.
4. Restore HIRA page checkpoint 단계에서 기존 최신 아티팩트 복원 메시지 확인.
5. Collect and verify independent location data 로그에서 아래 내용을 확인합니다.
   - HIRA RESUME GUARD local checkpoint 104/160 records=52000; no first-page preflight
   - HIRA national resume 104/160 next=105
   - HIRA national audit 105/160 ... (이후 한 페이지씩 저장)
   - HIRA coordinate independent repaired=N unresolved=M
6. 정상 검증 후 기존 자동 커밋 및 deploy-guard 호출 단계가 실행됩니다.
   Actions → RealDash — Collect and Deploy에서 후속 배포 완료까지 확인합니다.
7. API 장애/시간 제한으로 종료된 경우 최신 Artifacts 두 파일을 다운로드해 보존하세요.
   같은 옵션으로 재실행하면 저장한 페이지 중 누락 페이지만 이어받습니다.
   오래된 아티팩트는 30일 보관 설정이므로 만료 전 수동 백업도 권장합니다.

## 변경 사항
- 실제 #17 기준 79,910개 지역 기관이 모두 보존된 경우 전국 체크포인트의 해시, 페이지 행 수,
  고유 ID 및 첫 페이지 ID 해시를 로컬에서 검사해 다음 미저장 페이지부터 직접 수집합니다.
  이 경우 첫 페이지의 실시간 응답 없이 수집을 진행할 수 있지만 공개 승인은 하지 않습니다.
- 전국 500건 요청이 일시 실패할 경우 해당 페이지를 100건 단위로 재조회합니다.
  동일 총건수·행 수와 페이지 간 중복을 검사합니다. 기존 페이지 파일은 수정하지 않습니다.
- 전국 ID 79,910건 전수 일치 후 첫·마지막 페이지의 실시간 재검증 및 기존 지역 재검증을 요구합니다.
  마지막 검증에서 발생한 타임아웃은 저장된 160페이지를 삭제하지 않습니다.
  첫/마지막 페이지 응답에 실패하면 공개가 보류되고 다음 실행에서 재시도합니다.
  실제 원본 변경, ID 불일치, 중복 또는 해시 오류는 검증 기준에 따라 재수집 대상이 됩니다.
- 240000 응답 실패는 보류 상태로 유지합니다. 전국 원본 기관 ID가 정확히 일치해도
  직접 API 응답 검증 성공으로 기록하지 않습니다. 응답 오류와 전국 ID 대조 결과를 분리합니다.
- 좌표 복구는 전국 페이지 수집 오류 뒤에도 별도 최대 16회 API 요청, 시작 기준 약 240초의
  시간 제한으로 시도합니다(진행 중 네트워크 요청 시간은 추가될 수 있습니다).
  성공 증거는 regional/coordinate-recovery.json에 원본 행 지문, 데이터 세대, 좌표 출처,
  행 해시와 함께 저장되며 기존 HIRA 페이지 파일에는 변경을 가하지 않습니다.
  좌표가 확인되지 않은 기관은 이후 실행에서 다시 시도합니다.
- 동일 HIRA ID·이름의 정상 좌표 또는 공식 주소와 정확히 일치한 VWorld 주소 대표점만 사용합니다.
  기존 VWORLD_API_KEY secret 및 LOCATION_GEOCODE_ALLOWED=true repository variable이 있을 때
  VWorld 조회도 가능합니다. 미설정이어도 HIRA 좌표 복구는 작동합니다.
  추정 좌표를 만들지 않습니다. 실제 위치를 확인하지 못한 8건은 확정 복구로 표시하지 않습니다.
- v3.7.4의 부분 공개 기준은 그대로입니다. 전체 ID 대조·최종 원본 재확인이 성공하고
  좌표 누락 100건 이하 및 0.5% 이하라면 미확인 기관을 별도 명부에 유지하고 지도에서만 제외합니다.
  지역 직접 응답 실패와 미확인 좌표가 남아 있으면 체크포인트를 consumed 처리하지 않습니다.

## 최신 manifest 확인 항목
- nationalAuditPages: 160 / nationalAuditExpectedPages: 160
- nationalAuditNextPage: null
- nationalAuditPhase: publication-ready
- nationalIdentityMatch: true / nationalCoverageComplete: true / checkpointOnly: false
- missingRecords / unexpectedRecords / duplicateRecords: 모두 0
- nationalAuditRecords: expectedRecords와 일치 (기존 기준 79,910)
- coordinateRepaired / coordinateUnresolved: 실제 복구 건수와 미확인 건수 별도
- regionalErrors 또는 indirectCoverageRegions: 240000 직접 응답 오류 잔존 여부
- sources.medical.count: 유효 지도 좌표 기관 수. 좌표가 남으면 status.medical=partial.
- sources.medical.identityVerifiedRecords: 부분 공개 시 전체 검증 기관 수.
- final-national-probe + checkpointOnly=true: 모든 페이지가 저장됐으나 최종 원본 조회 대기.
- final-regional-probe + checkpointOnly=true: 지역 원본 재확인 대기.

## 로컬 테스트 (실제 API 미호출)
- Python 37개 회귀 테스트, LOCATION 거리/점수/도형 테스트, 변경 JS 문법 검사.
- #17 체크포인트 복사본과 모의 API로 첫 요청 105페이지, 160페이지 확보,
  기존 609개 페이지 파일 내용 유지, 모의 좌표 복구 8건 별도 저장,
  최종 첫 페이지 타임아웃 시 공개 차단, 다음 실행에서 페이지 중복 수집 없이
  79,910건 스냅샷 생성 및 stage 검증을 재현했습니다.
- 실제 나머지 27,910개 원본 기관/좌표는 API를 호출해야만 검증할 수 있습니다.
  모의 응답은 실제 증거가 아니고 ZIP에 의료 원본이나 가상 좌표는 포함되지 않습니다.
- 전체 사이트 원본이 없는 부분 패치 작업이므로 기존 apt-core.js에 의존하는
  브라우저 DOM 테스트는 실행하지 못했습니다. 기존 디자인/CSS/ico는 변경하지 않았습니다.
