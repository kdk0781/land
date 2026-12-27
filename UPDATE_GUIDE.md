# RealDash 2.0 — 기존 land 저장소 업데이트 안내

2026-12-27 | 대상: https://github.com/kdk0781/land | 공개 주소: https://kdk0781.github.io/land/

## 1. 3단계 설정 (필수)

### ① 기존 저장소 백업 및 파일 덮어쓰기
1. GitHub 저장소에서 **Code → Download ZIP**으로 백업합니다.
2. GitHub Desktop 또는 Git으로 기존 land 저장소를 로컬에 클론합니다. 이 ZIP을 별도 폴더에 풀고, 내용물을 **land 저장소 루트**에 복사하여 동일 이름의 파일을 덮어씁니다.
3. 숨은 폴더 **.github/workflows/data_pipeline.yml**도 반드시 교체합니다. 이 파일이 기존 자동화를 대체합니다. ZIP 파일 자체나 상위 폴더를 업로드하는 것이 아닙니다.
4. 기존 apt_trade_data.csv, trade_*.json, trade.json, map.csv, kb.json, convert_kb.py 등은 삭제하지 않아도 됩니다. 보관용이며 2.0 화면은 data/ 및 manifest.json을 사용합니다. 기존 데이터는 ZIP에 이미 변환되어 있습니다. 이 ZIP은 최초 설치용이므로 최신 수집 후 재적용 시 data/ 및 manifest.json을 덮어쓰지 마세요.
5. Commit → Push origin(main). 웹에서 업로드할 경우 .github 파일과 폴더 경로를 직접 확인하세요. GitHub Desktop이 가장 편리합니다.

Windows PowerShell에서 Git을 사용하는 경우 (기존 저장소가 다른 폴더에 있으면 해당 경로 사용):
```powershell
git clone https://github.com/kdk0781/land.git
cd land
# 압축을 풀어 이 폴더 안에 복사한 뒤
git status
git add index.html 404.html css js fetch_data.py update_all.py districts.json data manifest.json tests .github/workflows/data_pipeline.yml UPDATE_GUIDE.md
git commit -m "RealDash 2.0 data pipeline and analytics"
git push origin main
```

### ② 공공데이터 인증키 등록 (반드시 새 인증키)
기존 코드에 공개된 인증키는 폐기/재발급을 권장합니다. 이전 커밋에 남은 키도 재사용하지 마세요.
- 매매 상세 API: https://www.data.go.kr/data/15126468/openapi.do
- 전월세 API: https://www.data.go.kr/data/15126474/openapi.do
- 공공데이터포털에서 두 서비스 모두 활용 신청 후 승인(동일 일반 인증키 사용 가능 여부 확인).
- https://github.com/kdk0781/land/settings/secrets/actions → New repository secret
- Name: **MOLIT_SERVICE_KEY**
- Secret: 공공데이터포털의 일반(Decoding) 인증키 (Encoding 키도 스크립트에서 1회 정규화)
- 저장. 인증키를 index.html, script.js, fetch_data.py 또는 채팅에 붙여넣지 않습니다.

### ③ GitHub Pages 배포 소스 변경
- https://github.com/kdk0781/land/settings/pages
- Build and deployment → Source **GitHub Actions** 선택
- https://github.com/kdk0781/land/actions → **RealDash — Collect and Deploy** → Run workflow
- operation **deploy** 선택 → Run workflow (기존 자료만 새 UI로 먼저 배포)
- Settings → Actions → General에서 Actions 사용 및 workflow 권한을 확인합니다. 저장소 정책이 contents:write, pages:write, id-token:write를 허용해야 합니다.
- 배포 성공 확인 후 동일 워크플로를 operation **collect**, from_month/to_month는 비워서 실행.
- 실행 로그의 월별 수집 건수와 deploy 녹색 성공을 확인하고 사이트를 새로고침합니다.
- Pages 자동 배포는 봇 커밋에 의존하지 않습니다. 현재 워크플로 안에서 검증 후 artifact를 바로 배포합니다.
- 기존 Pages 배포 실패 시 소스가 GitHub Actions인지, github-pages environment 보호 조건이 있는지 확인하세요.

## 2. 데이터 자동 복구 및 실행
- 매일 03:17 KST 예정 (GitHub 큐 지연 가능). 이번 달 + 직전 달 + 미복구 월 1개(2026년 4월부터)를 자동 수집합니다.
- 미복구 월이 모두 복원된 후에는 최근 3개월을 갱신합니다. API 호출량 및 GitHub 저장소 용량을 모니터링하세요.
- 기존 2025년 4월~2026년 4월 수도권 자료 266,003건은 그대로 월별 파일로 변환되었습니다. 이 자료의 계약 해제 여부는 확인되지 않아 미확인으로 표시합니다.
- 2026년 4월은 부분 자료이므로 자동 복구 대상입니다. 이전 기간의 전국 확대 또는 장기 지연 해제 확인은 아래 수동 복구로 진행합니다.
- 수동 복구: operation=collect, from_month=202605, to_month=202607 처럼 한 번에 최대 3개월 입력. 현재보다 미래 월 불가. 특정 월만 복구는 from_month만 입력.
- 빠르게 최신 데이터를 확인하려면 202611~202612를 먼저 실행하고 나머지는 순차 복구하세요.
- 해당 월의 모든 설정 지역 매매/전세 API가 정상 응답하고 페이지 건수를 검증한 경우에만 월별 파일을 교체합니다. 하나라도 실패하면 작업 전체가 실패 표시되고 GitHub에는 커밋되지 않아 기존 배포가 보존됩니다.
- 20% 이상 급감한 이미 수집된 월은 방어적으로 실패 처리합니다. 실제 정정인지 수집 문제인지 확인한 뒤 운영자가 검토해야 합니다.
- 일부 지역 코드의 유효 여부는 실제 API 응답으로 확인 필요. districts.json은 기존 코드 맵을 업데이트한 기반이며 인천/화성 2026년 행정구역 개편은 월 기준 분기합니다. API의 과거 월 조회 정책과 실제 법정동 코드가 다르면 수집 실패 로그를 보고 목록 및 분기를 수정합니다. 과거 전체 지역의 완전성을 보장하는 코드 목록은 아닙니다.

## 3. 화면 사용
- 최신 거래 / 거래량 / 최고가 / 갭투자 기존 메뉴 유지
- 기간 신고가: 선택 기간 내 같은 지역·단지명·동일 전용면적의 직전 계약일 최고 초과 거래 (직거래 제외, 같은 날짜는 순서 가정하지 않음). 역대 최고가가 아닙니다. 단지명이 같은 단지 구분 및 과거 해제 미확인 한계가 있습니다.
- 최고 대비 하락: 이전 최고 대비 5% 이상 내려간 비교 가능 거래.
- 해제 거래: API에서 취소 정보가 확인된 거래만 별도 분류. 원본 CSV는 해제 정보 미확인이라 해제 모드에 표시되지 않습니다.
- 시장 동향: 계약월별 거래량과 중위 거래가. 누락월 건너뜀. 지수/공식 가격 변동률이 아님.
- 지역 히트맵: 선택한 시도·시군구 단위 거래량 강도 및 중위 가격 표 (지도 기반이 아님).
- 관심·비교: 거래 카드 → 거래 이력 → 관심 등록. 브라우저 저장, 최대 30개 보관, 최초 4개 월별 중위가 비교. 면적 필터로 동일 면적 구간 비교.
- 선택 기간만 로드 (초기 최근 확보 3개월, 최대 연속 12개월). 거래 통계는 선택 기간의 필터에 맞춰 갱신됩니다.
- CSV 저장: 현재 필터 결과 전체를 저장 (모드별 순위가 아니라 원거래 행; 해제 및 미확인 포함).
- 갭투자: 해당 월 동일 단지명/법정동/지번/전용면적의 순수 전세 매칭 평균. 매칭 불가 시 표시 제외. 기존 CSV의 전세평균은 원래 값을 보존합니다. 실거래 보증금은 개별 계약의 예상 임대가가 아닙니다.
- 대출/취득세/중개수수료 계산은 수정 가능한 가정 기반. 실제 적용 규제·감면 여부를 단정하지 않습니다. 이전 코드의 과거 규제 배지·자동 법정세율/LTV 강제 적용 및 생애최초 자동 감면은 제거했습니다. 직접 계산 버튼으로 별도 실행 가능.
- 모바일/라이트/다크, 카드 UI, 지역·기간·검색, 상세 거래 모달 유지.

## 4. 새 파일 구조
```
.github/workflows/data_pipeline.yml
index.html
404.html
css/style.css
js/script.js
fetch_data.py
update_all.py
districts.json
manifest.json
data/202504.json ... 202604.json
tests/test_pipeline.py
tests/test_frontend.cjs
UPDATE_GUIDE.md
```
- data/YYYYMM.json: 월별 검증된 원거래 스냅샷. 원본 CSV는 더 이상 매일 덮어쓰지 않습니다.
- manifest.json: 월별 위치/해시/계약일/수집 시각/자료 유형/건수. 프론트엔드 캐시 키와 자료 상태 구분.
- 과거 자료를 재구축하려면 기존 CSV가 없을 때는 이미 포함한 월별 파일을 사용. CSV가 있을 때는 update_all.py가 없는 월만 변환합니다.
- 실제 수집 중 실패하면 GitHub Runner는 로컬의 수정 데이터만 폐기하고 원격 저장소는 변경하지 않습니다. 로컬에서 직접 수집하면 성공한 월은 순차 저장되므로 재시도 전 파일 및 manifest를 검증하세요.

## 5. 검증 및 운영 한계
- Python 표준 라이브러리만 사용. 요청 키를 URL 인코딩하고 TLS 검증, 타임아웃/재시도/페이지 건수 일관성/오류 종료를 적용.
- Python 단위 테스트: `python -m unittest discover -s tests -v`
- JS 로직 및 원본 데이터 행 검증: `node tests/test_frontend.cjs`
- 데이터 검사: `python update_all.py`
- 로컬 미리보기: 저장소 루트에서 `python -m http.server 8000`, 브라우저 http://localhost:8000/ (파일 더블클릭은 fetch 제한으로 동작하지 않을 수 있음).
- 개발 환경에서는 실제 인증키를 사용하지 않았으므로 최신 실거래 다운로드, GitHub 권한/실제 배포는 아직 검증되지 않음. 브라우저 실행 파일 부재로 실제 렌더링 자동 검사는 미실행. 정적 HTML ID와 JS 문법/로직 검사를 진행.
- 참고 사이트의 신고가·하락·해제·단지 분석·지역 분석 기능 아이디어를 반영했으며 디자인, 내부 API, 데이터셋을 복제하지 않습니다. 경제지표, 청약, 학교 데이터 등은 해당 데이터 공급계약/API 및 갱신 검증이 필요한 별도 기능으로 이번 ZIP에서는 구현하지 않았습니다.
- 12개월 전국 데이터 선택 시 모바일 메모리/네트워크 부담이 있을 수 있습니다. 기본 3개월 또는 특정 기간 선택을 권장.
- 공식 API/정책 정보: https://www.data.go.kr/data/15126468/openapi.do , https://www.data.go.kr/data/15126474/openapi.do
- GitHub Pages 봇 커밋 제한: https://docs.github.com/en/actions/concepts/security/github_token

## 6. 롤백
GitHub에서 적용 커밋을 Revert하면 이전 코드로 복구할 수 있습니다. Pages Source를 기존 브랜치 배포로 되돌려야 이전 워크플로와 호환됩니다. 원본 CSV/JSON을 삭제하지 않았으므로 기존 데이터는 보존됩니다. 단, 이전의 노출 인증키를 다시 활성화하지 마세요.
