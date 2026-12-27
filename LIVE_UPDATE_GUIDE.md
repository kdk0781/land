# RealDash v2.1 — 최신 거래 자동 갱신 패치

## 적용 방법 (기존 data 폴더 유지)
1. ZIP 압축을 해제하고 아래 8개 파일을 GitHub `kdk0781/land` 저장소의 main 브랜치에서 동일 경로에 덮어쓰거나 신규 생성합니다.
   - `index.html`, `js/script.js`
   - `fetch_data.py`, `update_all.py`
   - `.github/workflows/data_pipeline.yml` (숨김 폴더 주의: GitHub 화면에서 기존 workflow 파일을 열고 편집/커밋해도 됨)
   - `tests/test_pipeline.py`, `tests/test_realtime.py`, `tests/test_frontend.cjs`
2. 기존 `data/`, `manifest.json`, `collection_status.json`, `apt_trade_data.csv`, `districts.json`, `css/`, `404.html` 등을 삭제하지 않습니다. 이 ZIP은 데이터가 없는 덮어쓰기용 패치입니다.
3. Settings → Pages → Build and deployment → Source를 GitHub Actions로 설정합니다. Settings → Actions → General에서 Actions 및 쓰기 허용 상태를 확인합니다.
4. Settings → Secrets and variables → Actions → Repository secrets에서 `MOLIT_SERVICE_KEY` 존재 여부를 확인합니다. 값은 공개되지 않습니다. 공공데이터포털에서 **국토교통부_아파트 매매 실거래가 상세 자료**, **국토교통부_아파트 전월세 실거래가 자료** 양쪽 활용 신청/승인 및 계정별 일일 호출 한도를 확인합니다. 키를 HTML/JS/README/GitHub 공개 파일에 저장하지 마세요.
5. Actions → RealDash — Collect and Deploy → Run workflow → `check-api` → Run workflow. 매매(trade)와 전세(rent) 각각 PASS 확인. 인증/한도 오류는 로그 코드와 포털 신청 상태를 확인합니다.
6. `fast` (기간 공란)으로 이번 달 매매 데이터를 먼저 수집하세요. `collect` (기간 공란)으로 이번 달 및 직전 달 매매·전세 데이터를 수집합니다. 각 실행의 Deploy verified artifact에서 배포 성공 후 사이트의 갱신 버튼(↻)을 누릅니다.
7. 2026년 5~10월 등 과거 누락 기간은 `backfill`로 한 달씩 채울 수 있습니다. 예: from_month=202610, to_month=202610. 너무 많은 실행을 같은 날 요청하면 API 한도에 걸릴 수 있으므로 여러 날에 나눕니다. 날짜 입력은 YYYYMM, 최대 3개월. `backfill` 공란이면 최신 2개월 및 과거 보완 1개월을 선택하고 과거 대상은 순환합니다.
8. `deploy`는 기존 저장 자료만 다시 게시하며 신규 API 요청을 하지 않습니다.

## 자동 수집/게시 정책
- 매시간 17분: 이번 달 매매 (UTC cron, 한국도 매시 17분). 최대 매매 API 요청 350회, 전세 호출 없음.
- 매일 03:43 KST: 이번 달/직전 달 매매·전세 재확인 및 과거 누락 또는 불완전 월 복구. 매매 최대 1,000회, 전세 최대 1,300회. 호출 수에는 재시도와 페이지가 포함됩니다. 통상 자동 매매 예산은 최대 9,400회/일이며 수동 실행 및 다른 서비스의 호출은 별도입니다. 실제 승인량에 따라 주기 조정이 필요합니다.
- GitHub Actions 일정은 보장 시각이 아니며 대기·수집·배포 지연이 가능합니다.
- 동일 월/지역의 기존 자료를 보존하면서 성공한 지역을 독립 저장합니다. 기존 v2 단위 자료는 지역별 정보가 없으므로 해당 월을 완전히 수집하기 전 일부 자료로 덮지 않습니다. 검증된 월 자료를 먼저 커밋/배포한 뒤 수집 장애는 별도 job에서 오류로 표시합니다.
- 전세 API 오류가 신규 매매 자료를 막지 않으며 직전 수집의 전세 평균을 활용합니다. 전세 표본이 없는 신규 단지는 다음 전세 수집 전까지 갭 계산에서 제외됩니다.
- 데이터 손실 예방: 기존 API 월/지역의 거래 급감(20% 초과) 또는 전국 거래 0건은 기존 자료를 보존하므로 공식 원본에서 실제 큰 변화가 발생한 경우 관리자 확인이 필요합니다.
- 사이트는 열려 있는 탭에서 2분마다 배포 목록을 확인하며 갱신 버튼도 제공합니다. 자동 최신기간은 가장 최근 수집 월부터 3개월 범위를 보여주고, 직접 선택한 기간은 유지합니다.
- "새로 확인"은 RealDash가 기준선 이후 처음 발견한 거래이며 국토부 공식 신고일이 아닙니다. 최초 수집은 기준선이므로 해당 메뉴가 처음에는 비어 있을 수 있습니다. 동일 거래의 일부 필드가 사후 정정되면 새 거래처럼 감지될 가능성이 있습니다.
- 최신 계약일과 최신 월 수집 날짜, 지역 수집 커버리지, 수집 실패 여부를 구분합니다.
- 국토부 자료 자체가 계약 즉시 공개되는 것은 아닙니다. 신고 및 공개 처리 후 API에 올라온 데이터가 다음 수집/게시 시 반영됩니다. 더 오래된 정정·해제는 과거 월 재수집 대상에 포함될 때 갱신됩니다.

## 장애 점검
- `MOLIT_SERVICE_KEY 미설정`: 저장소 Repository secret 등록 여부 확인.
- HTTP 401/403 및 API resultCode=30/31/32: 서비스 키 상태와 활용 신청, 접속 권한 확인.
- HTTP 429 및 API resultCode=22: 호출량 제한 여부 확인, 수동 요청 중단 후 새 쿼터 확인.
- 정상 수집 일부 실패: Collection-report가 실패해도 Deploy 성공이면 검증된 새 데이터가 이미 게시된 상태입니다. `collection_status.json` 또는 수집 로그에서 월·지역 오류를 확인합니다.
- `manifest.json`에서 months 목록과 latestDate, lastApiUpdate, collection 확인. data 폴더에서 이번 달 JSON 생성 여부 확인.
- 본 패치는 기존 저장소 복사본 기준 Python 테스트 12개, JS 단위 테스트, 13개월 266,003건 데이터 검증을 통과했습니다. 실제 API 키가 제공되지 않아 운영 인증, 실제 최신 건수 및 GitHub 배포는 검증하지 못했습니다.
