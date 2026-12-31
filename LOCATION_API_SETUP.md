# RealDash v3.7 SMART LOCATION — 설치 및 공공데이터 연결

## 1. 패치 설치 (기존 저장소를 삭제하지 마세요)
ZIP을 해제한 후 기존 land 저장소의 루트에 같은 경로로 덮어쓰기합니다. .github 숨김 폴더 포함.
기존 data/, manifest.json, collection_status.json, ico/, API Secrets, js/smart-map-config.js, location-data/는 이 패치로 변경하지 않습니다.
Pages 설정은 GitHub Actions 유지. Actions → RealDash — Collect and Deploy → Run workflow → deploy-guard를 실행하면 메뉴가 먼저 보입니다.
신규 입지 원본은 입지 데이터로만 관리합니다. 매매·전세 수집률/검증률과 합산하지 않습니다.

## 2. 단지 좌표 설정 (기존 Kakao 실시간 조회 권장)

**중요:** [국토교통부 지오코더 API 공식 설명](https://www.data.go.kr/data/15101106/openapi.do)은 요청 결과의 별도 저장을 금지합니다. 일반 발급 키로 VWorld 자동 저장을 활성화하지 마세요. 기존 SMART MAP의 Kakao JavaScript 키는 SMART LOCATION의 “카카오 주소 실시간 조회” 버튼에서도 사용할 수 있으며 좌표를 서버·브라우저 저장소에 저장하지 않습니다. 자동 매칭에는 재배포 가능한 공식 좌표 CSV를 우선 사용하십시오. 아래 VWorld 서버 수집 옵션은 제공기관으로부터 별도 서면 저장·공개 허락을 받은 특수 경우에만 활성화할 수 있습니다.
1. https://www.vworld.kr/ 접속 → 로그인 → 오픈API 인증키 발급 및 주소 검색/좌표 변환 사용 설정.
2. HTTPS 서비스 도메인 https://kdk0781.github.io 를 등록할 수 있는 경우 등록. 인증키의 서버 호출 허용 여부와 결과의 저장·재배포 허용 범위를 반드시 확인합니다.
3. GitHub land → Settings → Secrets and variables → Actions → Secrets → New repository secret → VWORLD_API_KEY에 키 저장.
4. 제공기관의 별도 서면 저장 및 공개 재배포 허락을 확보한 경우에만 Variables → New repository variable → LOCATION_GEOCODE_ALLOWED = true. 허용되지 않거나 서버 호출 제한이 있으면 설정하지 말고 공식 좌표 CSV를 사용합니다.
5. LOCATION GUARD의 location-update 실행. budget 기본 100, 상한 500. 기본적으로 빈 주소/기존 매칭은 제외합니다. 남은 단지 주소는 일별로 회전하면서 재시도합니다. 지번 대표점이며 단지 입구나 동별 정밀 위치가 아닙니다. VWorld 실제 응답은 키 설정 후 확인 필요.
6. 브라우저의 기존 Kakao JavaScript 키는 그대로 유지. 주소 API 키를 프론트엔드에 넣지 않습니다.

## 3. 의료 API (선택)
공공데이터포털 https://www.data.go.kr/data/15001698/openapi.do → 활용신청 → 일반 인증키(Decoding) 발급.
GitHub Secrets에 LOCATION_DATA_KEY 추가. 기존 실거래 키와 별도 이름으로 관리하며 키 자체를 ZIP/코드/URL에 쓰지 않습니다.
location-sources.example.json을 복사하여 location-sources.json으로 저장하고 medical 항목을 아래와 같이 설정합니다.
```json
"medical": {"api":"hira","source":"건강보험심사평가원 병원정보서비스","url":"","allowPublish":true,"nationwide":false,"maxRejectedFraction":0.05}
```
HIRA 병원기본목록 XML 페이지를 수집합니다. 응답 건수, 페이지 중복, 누락을 확인하고 좌표 없는 행은 허용한 비율 이내에서만 제외·표시합니다. 실제 키, 승인, 쿼터에 따라 실패할 수 있고 약국 및 의료 수준/진료 가능 여부는 포함하지 않습니다. 재배포 범위를 확인하고 출처를 유지하세요.

## 4. 나머지 공식 데이터 (CSV/GeoJSON)
공공데이터포털에서 CSV를 다운로드하고 아래 파일명에 맞춰 location-input/에 넣거나, 재배포 가능한 HTTPS 직접 파일 다운로드 URL을 location-sources.json의 url에 지정합니다. 포털 소개 페이지의 URL은 파일 URL이 아닙니다.
| 파일 | 원본 |
|---|---|
| rail.csv | https://www.data.go.kr/data/15013205/standard.do |
| bus.csv | https://www.data.go.kr/data/15096280/standard.do |
| school.csv | https://www.data.go.kr/data/15021148/standard.do |
| zones.geojson | https://www.data.go.kr/data/15159265/fileData.do |
| life.csv | https://www.data.go.kr/data/15083033/fileData.do (선별 생활 관련 업종, 대용량 유의) |
| park.csv | https://www.data.go.kr/data/15012890/standard.do |
| medical.csv | HIRA 승인 받은 좌표 포함 공개 자료 (API 대신 가능) |
| apartments.csv | 공식 단지 위치 좌표 및 주소를 확인한 자료 |

시설 CSV 공통 권장 컬럼: name,lat,lon,extra. UTF-8 또는 CP949. 위도/경도는 WGS84 십진수 (EPSG:4326). 표준 데이터의 한국어 시설명·위도·경도 일부 별칭 지원. 운영 중인 학교, 일반 생활시설 등 필요한 범위로 선별하고 출처에 명시하세요. 이름·좌표가 빠진 행은 원칙적으로 거부하며 maxRejectedFraction을 설정 시 최대 5%까지 제외를 허용합니다. 제외 행이 있을 경우 전체 충족으로 표시하지 않습니다. 원본이 너무 큰 경우 정규화/압축 해제 후 필요한 범위의 CSV로 분할·통합 준비 (한 원본 280MB 다운로드 한도, 단일 타일 24MB 검증 한도).
단지 CSV: id(선택),sido,gu,dong,name,address,lat,lon. address는 실거래 단지 목록에 저장된 **지번**입니다. ID를 알고 있더라도 주소 전 필드가 일치해야 합니다. ID 없으면 주소+단지명 정확히 일치하는 한 단지에만 매칭합니다.
통학구역: 공식 SHP를 QGIS에서 EPSG:4326 GeoJSON으로 내보낸 뒤 'name' 속성에 학구명/학교명을 지정. Polygon 또는 MultiPolygon만 지원. 좌표 순서 경도,위도. 학교 위치 CSV만으로 통학구역 추정하지 않음. SHP 원본 및 학구도 정보는 교육청 기준 확인.
각 사용 유형에 source, allowPublish:true를 지정. 전국 범위와 원본 완전성이 직접 확인된 경우만 nationwide:true. 기본 false. 날짜/범위는 source 설명에 포함. 기본 구성은 실제 데이터 미설정이며 임의 데이터 없음.
URL이 키를 요구하는 정규화 CSV 다운로드라면 url에 {serviceKey} 자리표시자를 사용 가능. 이 값은 서버에서 LOCATION_DATA_KEY로 치환합니다. 공개 URL에서 HTML/JSON 대신 CSV가 반환되어야 합니다. 키가 붙은 실제 URL을 저장/공유하지 마세요. 다른 일반 JSON/XML API는 이 CSV 입력 형식으로 변환이 필요합니다. 버스 표준데이터 API가 JSON/XML만 제공되는 경우 name,lat,lon,extra CSV로 변환해야 합니다. 버스/학교/공원/생활/학구는 공식 파일 가져오기 방식; 직접 API 연동은 VWorld, HIRA만 구현.

## 5. 실행/확인
Actions → RealDash — LOCATION GUARD → Run workflow:
- location-update: 신규 원본 수집, 좌표 매칭, 공간 분할, SHA256 검증, 검증 snapshot 커밋
- location-repair: 동일한 독립 검증 및 실패 자료 재수집, 기존에 저장한 좌표 유지
- location-check: 현재 저장된 snapshot 검증만 (배포 없음)
기본 매일 04:27 KST 예약 (GitHub 예약 지연 가능), 성공적으로 커밋되면 deploy-guard 자동 요청. 자동 요청이 실패하면 수동 deploy-guard.
실패한 원본은 이전 정상 snapshot 보존, 5% 초과 건수 감소는 교체하지 않음(정당한 원본 범위 감소만 allowShrink:true). Git 충돌은 rebase 후 최대 4회 push 재시도, 충돌이 계속되면 실행 artifact(14일) 보존, 다음 실행에서 최신 검증 artifact의 이전보다 최신 유형만 복원 시도. 강제 push 없음. 파일 해시 불일치 시 공개 artifact에서 해당 유형 제외. Keys 미설정 또는 접근 제한이면 상태에 미설정/실패 표시. 원본 파일 또는 URL이 없는 유형은 새로운 데이터가 생성되지 않습니다. 별도 백업 복구는 원본 정상화 후 다시 실행.
경로: https://kdk0781.github.io/land/js/location.html
LOCATION GUARD: 유형별 상태, 저장 시각, 유효 건수 확인. 최초는 미설정 상태 정상. 실제 전국 수집 완전성은 범위 확인과 원본 대조 전 보장 불가.
점수: 선택 반경 R 내 가장 가까운 시설의 거리 d에 대해 max(0,100×(1−d/R)), 6가지 시설유형 가중 평균. 미확인 유형 제외, 가중 자료 충족률 함께 표시. 거리 직선거리, 실측 도보/출퇴근 시간 아님. 자료 출처·시점, 사용자 가중치, 시설 거리 및 경계 결과는 PDF/CSV 보고서로 저장. 좌표 수동 입력은 미검증으로 표시하며 공유 링크에는 입력 위치를 포함하지 않습니다.

## 6. 로컬 검사
python -m unittest discover -s tests -p test_location_guard.py
node tests/test_location.cjs
python location_guard.py verify
python location_guard.py stage --output _site/location-data
기존 21개월 자료는 수정하지 않음. 실제 새 API 인증·전국 좌표·공식 경계는 설정 이후 검증.
