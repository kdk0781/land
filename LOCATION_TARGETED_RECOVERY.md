# RealDash v3.7.7 — LOCATION TARGETED RECOVERY

## 적용 순서 (기존 저장소 유지)
이 ZIP은 v3.7.6 위에 덮는 **부분 패치**입니다. 기존 GitHub 저장소의 파일을 삭제하지 마세요.
ico, CSS, 다른 화면, 실거래 data, apt index, location-data, location-sources.json, 기존 Secrets와 Variables, 기존 GitHub Actions 의료 아티팩트는 그대로 유지합니다.
ZIP에 실제 의료기관 원본/키/체크포인트는 포함하지 않았습니다.

1. ZIP 해제 → 동일한 상대 경로로 main의 파일을 추가/교체. 숨김 폴더 .github도 포함해야 합니다.
2. GitHub Actions → RealDash — LOCATION GUARD → Run workflow.
3. Branch=main, operation=location-repair, medical_target=auto, budget=0, medical_pages=200.
4. Restore HIRA page checkpoint에서 최신 정상 아티팩트 복원 확인. #20 또는 이후 정상 체크포인트가 있어야 기존 데이터를 이어받습니다.
5. 실행 후 Artifacts 2개를 보존하고 공개 SMART LOCATION / location-data/manifest.json 확인.
6. 의료 자료가 아직 미완료면 진단과 잔여 종별 ID를 확인한 뒤 같은 설정으로 이어받습니다. 연속 연결 실패만 발생하면 무한 재실행하지 말고 API 제공기관 상태를 점검하세요.
7. 최종 검증 통과 시 기존 자동 커밋 및 deploy-guard 배포 호출로 공개. 후속 Pages 배포 성공까지 확인합니다.

medical_target 옵션:
- auto: 기본값. 저장분이 충분하고 전국 조회의 반복 실패가 확인된 경우 독립 복구 경로로 전환.
- national: 전국 원본 페이지 집중(대체 종별 경로 실행 안 함).
- coordinates: 저장분이 충분할 때 좌표만 우선 조회. 실행 후 중간 저장, 자동 공개하지 않음.
- region: 저장분이 충분할 때 미확인 지역만 우선 조회. 실행 후 중간 저장, 자동 공개하지 않음.
- 초기 자료가 충분하지 않을 경우에는 기존 수집 절차로 돌아갑니다.
기존 VWORLD_API_KEY 및 LOCATION_GEOCODE_ALLOWED=true 설정이 있을 때만 공식 주소 대표점 조회를 사용합니다. 미설정이어도 정확한 HIRA ID와 이름 조회는 작동합니다.

## #20 실제 아티팩트 분석
- 전국 104/160 페이지, 52,000 고유 ID. 105~151페이지 47개 요청이 각각 500행 타임아웃.
- 152페이지 시도 직전 시간/요청한도(budget) 도달. 분할 단계 시작 전 종료, 새 조각 0개.
- 240000의 첫 페이지 타임아웃 2회 누적. 실제 빈 지역인지 미확인.
- 16개 지역 409페이지, 79,910개 고유 ID, 지역 간 중복 0.
- 전국 52,000 ID 모두 지역 집합에 포함. 미대조 27,910 ID.
- 남은 ID 분포: 한의원 14,887, 치과의원 8,941, 보건진료소 1,897, 보건지소 1,280,
  한방병원 623, 보건소 249, 조산원 17, 보건의료원 16.
- 좌표 미확인 8건. 좌표 회복 체크포인트 records 빈 상태.
- API 서버 내부 원인(깊은 페이지 처리 비용, 서비스 장애 등)은 체크포인트만으로 확정할 수 없음.

## 변경 내용
1. 전국 반복 실패 회로 차단: 연속 전송 오류 3회 후 그 요청 경로를 중단, 2/4초 대기, 호출 시간/건수 제한.
2. 전국 직접 복구: 1000행(정렬되는 원본 500행 두 페이지), 250행(원본 페이지의 반쪽), 500행을 제한적으로 탐색. 성공 응답만 해시 검증 후 저장. 시작 페이지 순환.
3. 독립 의료기관 종별 대조: 미대조 ID가 포함된 모든 종별에 대해 공식 병원기본목록 clCd 필터의 전체 결과를 별도 수집.
   종별 전체 총건수·행수·종별·ID 집합 일치, 중복 0, 지역 목록과의 일치, 기존 전국 ID가 지역 집합에 포함되는지 검사.
   원본 전국 페이지는 변경하거나 가짜로 생성하지 않음. 종별 체크포인트는 national-audit/targeted-types/<generation>/<code>에 보존.
4. 지역과 좌표를 전국 경로보다 먼저 독립 확인: 240000의 1행 요청, 좌표는 yadmNm 이름 필터로 조회 후 해시된 동일 ID, 이름, 종별의 정확한 일치만 허용.
   좌표가 없으면 기존 미확인 기록 유지. 선택적인 공식 주소 대표점은 명시적 허용 설정 필요.
5. 오류 코드 05를 시간 초과로 구분, 경로별 호출 수/오류 유형/API 응답 코드 통계 표시. 키/URL/원문 오류 문자열은 로그에 기록하지 않음.
6. 독립 검증 경로 최종 공개: 기존 정상 전국 104페이지 + 나머지 ID 전수 종별 대조의 합집합이 전국 공식 총건수 및 지역 집합과 완전히 일치하고,
   모든 필요한 종별 첫 페이지와 전국 첫 기관·총건수, 지역 첫 페이지 원본 재확인 성공 시에만 공개 승인.
   이는 **새로운 독립 ID 대조 경로**이며 원래의 160/160 전국 페이지 직접 검증과 다른 방법입니다.
   전국 직접 페이지가 104/160이어도 기관 ID 검증이 79,910/79,910일 수 있으며 둘을 구분하여 표시합니다.
   240000 직접 응답 오류는 전수 ID 대조가 성립해도 따로 표기합니다. 지역 API 자체 성공이나 0건 확정으로 바꾸지 않습니다.
   미확인 좌표는 기존 부분 공개 기준(100개 이하 및 0.5% 이하)과 명부 분리 규칙 적용. 지도 좌표 100%로 표시하지 않습니다.
7. 기존 실거래 파이프라인, 사이트 디자인 및 ico에는 변경 없음. SMART LOCATION 상태 문구와 버전 캐시만 변경.

## 확인 값
- nationalAuditPages / nationalAuditExpectedPages : 전국 원본 완성 페이지 수. 실제 104/160이면 65%.
- targetedNationalProbes : 실제 시도한 페이지/크기/결과.
- targetedNationalLane / targetedPartitionLane / targetedCoordinateLane / targetedRegionLane : 실행별 경로 호출·오류 현황.
- targetedVerifiedIds / targetedExpectedIds : 전국+종별 ID 대조 건수(지역 ID 일치 기준, 자체 최종 공개 승인과 별도).
- targetedCompletedTypes / targetedRequiredTypes : 독립 종별 수집 완료수.
- targetedTypeProofComplete : 종별 최신 첫 페이지 검증까지 완료.
- targetedFreshNationalAnchor : 전국 첫 기관·총건수 재검증 완료.
- nationalAuditMethod=national+type-filter : 종별 대체 경로에 의한 검증(전국 페이지 100%와 구분).
- nationalCoverageComplete=true, nationalIdentityMatch=true, checkpointOnly=false, code=ok : 최종 ID 검증 승인.
- coordinateRepaired, coordinateUnresolved : 지도 좌표 실복구/미확인.
- indirectCoverageRegions : 직접 API 응답은 확인되지 않은 지역.

## 로컬 테스트와 제한
Python 회귀 테스트 51개 통과, JS 문법 및 위치 거리/도형/점수 테스트 통과.
실제 #20 체크포인트 사본을 사용한 모의 API 재현: 전국 105페이지 이후 및 240000 계속 타임아웃, 종별 필터 정상 응답 가정,
전국 페이지 104/160 그대로, 기관 ID 79,910/79,910 전수 대조, 좌표 유효 79,902 · 미확인 8, 원래 609개 페이지 파일 내용 변동 없음.
모의 요청: 종별 89회, 지역 18회, 이름 8회, 전국 4회. 원본 의료시설 위치를 임의 복구하지 않음.
실제 API 키나 운영 API 응답을 사용한 시험은 하지 않았습니다. 실시간 데이터 변경, 서비스 장애, 필터 응답 실패 시 공개 상태는 보류됩니다.
전체 사이트 UI 회귀 테스트는 기존 apt-core.js가 패치 작업 원본에 없어 실행할 수 없었습니다. 기존 UI/CSS/ico를 변경하지 않았습니다.

## 공식 참고
- 병원정보서비스 (clCd, yadmNm 등 요청변수): https://www.data.go.kr/data/15001698/openapi.do
- HIRA 종별 코드체계 (HL7 Korea KR Core): https://www.hl7korea.or.kr/fhir/krcore/CodeSystem-hira-healthcare-organization-types.html
