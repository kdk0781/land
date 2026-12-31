# RealDash v3.7.1 LOCATION API RECOVERY — 적용 및 복구 안내

## 현상과 수정 범위
v3.7 LOCATION GUARD #2는 17m25s 후 성공 표시였으나 공개 manifest에서 medical=failed, sources={}였습니다. 로그는 예외를 숨겨 정확한 API 측 실패 원인은 확인할 수 없었습니다. v3.7.1은 실패 진단, 사전 점검, 체크포인트, 재시도, 성공 판단을 수정합니다. 실제 정상 수집은 사용자 키로 실행한 후 확인합니다.

## 적용 순서
1. 기존 land 저장소 파일을 삭제하지 말고 이 ZIP의 변경 파일 8개를 동일 경로로 덮어쓰기 (.github 포함). 기존 location-sources.json, LOCATION_DATA_KEY, ico/, data/, 매매·전세 manifest.json, collection_status.json, 기존 수집/복구 workflow 그대로 유지.
2. Actions → RealDash — LOCATION GUARD → Run workflow → location-check-api 먼저 실행. 신규 의료 API 연결·인증·첫 페이지 확인만 수행 (단지 인덱스 생성·커밋·배포 없음). 성공 예: HIRA preflight OK total=... page_size=... first_rows=...; 실패 시 코드/원인 확인.
3. 사전 점검 성공 후 location-update (budget=100, medical_pages=200 기본). budget은 선택적 VWorld 주소 조회용. medical_pages는 이번 실행에 추가 저장할 의료 페이지 상한.
4. 전체 페이지 수집이 완료되면 정상 자료와 진단이 location-data에 커밋되며 DEPLOY GUARD 자동 요청. 실패/수집 진행 중에도 진단 manifest와 기존 정상 스냅샷을 저장/배포 요청 후 최종 report를 실패(빨간색)로 표시하므로 수집을 성공으로 착각하지 않도록 합니다.
5. 진행 중 또는 일시적 장애라면 location-repair 실행. 검증된 이전 artifact의 페이지를 이어받습니다. 매일 04:27 KST 일정도 유지. 호출량 제한이면 승인된 트래픽/다음날 한도를 확인 후 재실행합니다.
6. 자동 배포가 안 된 경우에만 기존 RealDash — Collect and Deploy → deploy-guard 실행.
7. https://kdk0781.github.io/land/js/location.html → LOCATION GUARD 확인. 전체 페이지와 합계, 제외 행, 데이터 출처 표시. https://kdk0781.github.io/land/location-data/manifest.json 의 sources.medical 및 diagnostics.medical 확인.
8. location-check는 저장된 스냅샷 해시 검증 전용. 의료 API 성공 여부의 확인은 manifest 또는 report.

## 기존 설정 그대로
location-sources.json의 medical 설정은 기존과 동일. 키는 GitHub Actions Secret LOCATION_DATA_KEY에만 보관. 인코딩/디코딩 키 모두 처리하며 키, 요청 URL, 원문 오류 문자열을 로그나 artifact에 남기지 않음.
옵션 "pageSize":500 (100~1000 범위; 파라미터 오류 시 500/100으로 자동 축소). 기존 maxRejectedFraction:0.05 상한은 그대로. nationwide:false는 원본 전국 완전성을 독립 확인하기 전 유지. allowPublish:true는 이용허락 확인 후 유지.

## 진단 코드
- key-missing: Secret 이름/등록 확인.
- auth: API 활용승인, 키 유효 여부, 서비스 활성화 확인.
- quota: 제공기관 일일 호출량/요청 제한 확인, 제한 해제 후 repair.
- timeout/network/server: 일시 오류 최대 3회 시도. 이후 체크포인트 보존, repair.
- parameter: 유효 파라미터 또는 페이지 크기 제한 확인.
- response-format/api-error/empty: 실제 XML 응답 형식/오류 코드 확인.
- page-mismatch/dataset-changed/duplicate: API 중 페이지 변경/중복. 불완전 스냅샷 공개 금지. 다음 실행 새 수집.
- coordinates: 좌표 없는/범위 오류 행이 허용 비율을 초과. 임의 좌표 생성하지 않음.
- shrink: 이전 검증본 대비 급감 방지. 정당한 감소를 원본 검증 후에만 allowShrink 설정.
- budget: 페이지/시간 한도, 정상 저장된 페이지 이어받기. 전체가 수집된 것은 아님.
- internal: 기타 검증/파일 오류. 로그 및 manifest 확인.

## 저장 및 복구
페이지 단위 원자 저장 + SHA256, 기관 식별자 해시(원본 암호화 ID 미저장), 페이지 번호·원본 totalCount·중복 확인. 첫 페이지 기관 집합 및 총 건수가 이전과 일치할 때만 이어받음. 변동 감지 시 새로 시작. 체크포인트는 Actions artifact(hira-checkpoint, 7일 보관), 최대 3일 이내 수집만 재사용합니다. 정상 종료/처리 가능한 오류 시 artifact 저장. 강제 취소/runner 강제 종료/업로드 자체 실패 시 해당 실행의 미업로드 페이지는 보존되지 않을 수 있습니다. 25분 수집 시간 상한과 200페이지 기본 상한으로 종료 전 업로드 시간을 확보합니다. 매 회차 preflight로 첫 페이지는 재조회되며 전체 검증을 완료하기 전에는 미완성 의료 타일을 공개하지 않습니다. 저장본이 있으면 실패 시 이전 정상 데이터 유지. 공개 API의 자체 변경 가능성이 있어 전 세계/전국 시설 전수의 독립적 100% 정확성은 별도 대조가 필요합니다.

공식 API: https://www.data.go.kr/data/15001698/openapi.do
기존 실거래 데이터와 ico 파일은 패치에 포함하지 않음.
