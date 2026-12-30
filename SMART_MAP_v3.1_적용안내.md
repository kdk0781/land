# RealDash v3.1 SMART MAP
## 적용 방법 (기존 v3.0 위에 덮어쓰기)
1. ZIP을 풀고 내부 파일/폴더를 GitHub land 저장소 루트에 기존 경로대로 덮어씁니다. 숨김 폴더 .github/workflows/data_pipeline.yml도 반드시 반영합니다. 기존 데이터, manifest.json, collection_status.json, ico 폴더는 삭제하지 마세요.
2. Settings > Pages > Build and deployment > Source는 기존 GitHub Actions를 유지합니다.
3. Actions > RealDash — Collect and Deploy > Run workflow > main > deploy-guard 실행. 수집 데이터를 새로 호출하지 않는 배포 모드입니다.
4. SMART MAP — prepare administrative boundary layer, DEPLOY GUARD seal, deploy, 공개 검증을 확인합니다. 지도 경계 준비 실패 시 기존 대표 위치 지도로 복귀하며 거래 데이터 및 단지 분석 배포는 유지합니다.
5. https://kdk0781.github.io/land/js/map.html 에서 경계 클릭, 확대·축소, 드래그, 전국 지도를 확인합니다. DATA GUARD에서 지도 파일 해시와 경계 준비 상태도 확인하세요.
## 카카오 지도 연동 (단지 지번/장소 조회에 필요)
- https://developers.kakao.com/ 에서 내 애플리케이션을 만든 뒤 앱 키의 JavaScript 키를 복사합니다. REST API 키나 Admin 키는 넣지 마세요.
- 앱의 Web 플랫폼/JavaScript SDK 도메인에 https://kdk0781.github.io 를 등록하고 카카오맵 사용 설정이 필요한 경우 활성화합니다.
- js/smart-map-config.js의 빈 따옴표 안에 JavaScript 키를 넣고 저장소에 업로드합니다. 이 키는 브라우저에 공개되는 키이므로 허용 도메인을 제한하세요.
- deploy-guard를 다시 실행합니다. 단지 선택 > 단지 위치 확인 > 반경 선택 > 주변 단지 비교를 사용합니다. 지번 일치 실패 시 임의 핀을 만들지 않습니다. 지번이 원본에 없을 때만 단지명·행정지역·아파트 카테고리가 일치하고 유일한 지도 장소를 사용하는 보수적인 대체 경로가 있습니다. 지도 장소 위치는 지적 경계·실제 출입구·단지 중심점 보장이 아닙니다. 일치하지 않거나 다수 결과면 미확인으로 처리합니다.
- 후보는 동일 구, 동일 동 우선, 면적 ±2㎡, 최대 20개입니다. 도로거리 아닌 직선거리로 정렬하며 반경 내 모든 단지를 보장하지 않습니다. 매매는 정상 거래 중위가, 전세는 계약수 가중 월별 평균을 사용합니다. 카카오 지도 조회 결과는 별도 서버나 브라우저 저장소에 보관하지 않습니다.
## 경계 데이터
- 통계청 SGIS (공공누리 제1유형), vuski/admdongkor (CC BY 4.0): https://github.com/vuski/admdongkor
- 2026-04-01 기준 WGS84 경계, 기존 17개 지역 기준 유지 목적. 시군구 묶음과 단순화가 적용되어 최신 행정경계 또는 지적 측량용 지도가 아닙니다.
- GitHub Actions에서 다운로드 후 Shapely를 사용하여 집계/캐시하고 smart-map/boundaries.json을 Pages에 생성합니다. 경계 파일 자체는 ZIP에 포함하지 않습니다. 지도 단순화 데이터는 실제 경계와 미세한 차이가 있으며, 확인되지 않은 지역은 회색 표시입니다.
## 검증 범위
- 기존 수집/검증/면적 정제/복구 스크립트 및 원본, ico 폴더를 수정하지 않습니다. 기존 배포 검사에 경계 파일 해시를 추가했으며 독립 단지 인덱스 복구는 유지합니다.
- 로컬 테스트: Python 26개 테스트, SMART MAP core, v3.0 지도 UI(공개/백업), MARKET UI, 14,300단지/1,024개 상세 파일의 배포 전 검사 통과. 실제 전국 경계 다운로드 및 카카오 실서비스 호출은 GitHub Actions 및 실제 키 설정 후 확인 필요합니다. 실서비스 21개월의 100% 수집률·검증률은 배포 뒤 공개 manifest로 별도 확인해야 합니다.
