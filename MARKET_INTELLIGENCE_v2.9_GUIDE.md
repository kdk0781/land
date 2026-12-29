# RealDash v2.9 — MARKET INTELLIGENCE

## 설치 및 최초 실행
- 이 ZIP은 정상 동작 중인 v2.8.3용 덮어쓰기 패치입니다.
- 현재 main을 백업한 뒤 ZIP 내부 파일·폴더를 저장소 최상위(index.html 위치)에 병합합니다. 기존 디렉터리를 통째로 삭제하지 않습니다.
- 숨김 폴더의 `.github/workflows/data_pipeline.yml`을 반드시 교체합니다. 가능하면 GitHub Desktop 등에서 한 커밋으로 올립니다.
- 기존 data/, ico/, manifest.json, collection_status.json, 모든 기존 CSS, fetch_data.py, update_all.py, build_apt_index.py, recovery_target.py, deploy_monitor.yml, recovery* 폴더는 그대로 보존합니다. 새 CSS는 market-intel.css 한 개입니다.
- Settings → Pages → Source: GitHub Actions 유지. 기존 MOLIT_SERVICE_KEY는 변경할 필요 없습니다. realdash-index 브랜치는 소스가 아니라 공개 백업 전용입니다.
- 업로드 후 자동 실행이 종료되면 Actions → RealDash — Collect and Deploy → Run workflow → main → operation: **deploy-guard** → 기간 비워두기 → 실행합니다. 기존 공개 자료로 인덱스를 생성해 배포하며 국토부 API를 재호출하지 않습니다. 업로드로 이미 v2.9 배포 검증이 성공했다면 추가 실행은 불필요합니다.
- 데이터 복구가 새로 필요해지면 기존 collect/repair/sanitize-recover를 그대로 사용하세요. 이번 업그레이드는 수집률의 변경이나 재수집을 요구하지 않습니다.

## 신규 기능
### MARKET LAB → MARKET INTELLIGENCE
- 전국/시·도/시·군·구별 시장 현황, 전체·60㎡ 미만·60~85㎡·85㎡ 초과 면적 필터.
- 최근 마감 1개월 또는 3개월과 직전 동일 길이 기간 비교. 월별 최신 데이터와 매매·전세 표본 건수, ㎡당 가격, 원본 검증 상태.
- 지역별 상승·하락·보합 및 거래량 증감, 가격/거래량 기준 정렬, 지역 검색 및 선택. 상승/하락은 매매 가격 변동 기준이며 거래량 증감은 별도 표시.
- 중개사무소/작성자 선택, 지역 시세 브리핑 복사, PDF 인쇄, 현재 지역 비교 목록 CSV(표본 부족은 빈 값).
- 기존 MARKET LAB의 상세 필터, 단지 비교, 관심 단지 기능은 이전과 동일합니다. 신규 패널 필터는 기존 LAB 필터와 별개입니다.

### LAND SIGNAL
- 주간 분석 위에 지역 월간 시장 브리핑 추가. 시·도/시·군·구 선택과 연동, 기존 날짜·단지·관심 조건과 독립.
- 상세 분석 링크로 MARKET LAB의 동일 지역을 전달합니다. DATA GUARD 화면에는 표시하지 않습니다.

## 산출 방법 및 주의사항
- 기존 면적 필터를 통과한 APT INSIGHT 상세 파일만 집계합니다. 정상 매매(해제 여부 false)만 매매 분석, 전세는 지번 확인·유효 면적·독립 월별 계약 집계만 사용합니다. 귀속되지 않은 전세 및 면적 이상 거래는 원본을 보존하되 분석에서 제외합니다.
- 매매: 개별 거래금액 / 전용면적의 월별 중위가, 비교 기간은 월별 중위가의 단순 평균. 전세: 월별 독립 전세 계약 집계의 보증금 / 전용면적을 계약 건수로 가중 평균. 단위 만원/㎡. 거래량은 기간 내 정상/적격 표본 계약 수 합계.
- 가격 ±2% 이상 상승/하락, 그 미만 보합. 거래량 ±10% 이상 증가/감소, 그 미만 유사. 이는 설명 가능한 규칙이지 미래 가격 예측이나 가격 지수가 아닙니다.
- 기간 비교는 마감 계약월 기준(한국시간 당월 제외), 각 비교 월에서 전국 서비스별 수집 및 원본 검증 완료, 각 지역별 월 표본 5건 이상, 동일 행정구역 코드 범위 필요. 일부 월 미검증 시 해당 서비스에 판단 보류 표시. 매매 또는 전세만 정상인 경우 각각 독립 판단. 전국·시도 범위는 명칭 기준, 시군구 코드 구성 변경은 보수적으로 비교 제한. 시도 내 경계 조정 등 구성변화가 가격에 영향을 줄 수 있습니다.
- 월별 화면에 당월은 잠정 표시. 신고 시차와 정정, 단지·면적·층 구성 차이 등으로 수치가 변동할 수 있습니다. 매물 호가·감정평가·정확한 개별 계약 시세를 대체하지 않습니다.
- 복사/CSV/인쇄 결과는 브라우저에서 생성하며 중개사명이나 작성자 정보를 서버에 전송하지 않습니다.

## 배포·백업
- 기존 build_apt_index.py 다음 단계에서 build_market_index.py가 검증된 APT 카탈로그 및 상세 파일을 읽고 `apt-index/market.json` 생성. 월별 해시 및 지역·면적별 집계 건수/형식, 정상 매매 건수와 독립 전세 합계를 배포 검사에 포함.
- deploy_status.json에 v2.9, 신규 market.json 및 JS/CSS 해시 포함. 기존 면적 검증 보고서 유지.
- realdash-index 백업 브랜치에 market.json 추가, release.json의 marketSha로 검증. 구버전 포인터에서 non-force push로 새 커밋 생성. 기존 백업과 main 기록 보존.
- UI는 Pages 우선, 같은 공개 manifest SHA와 일치하는 백업 포인터 및 immutable 커밋의 marketSha 확인 후 복구 경로 사용. 양쪽이 오류이면 그 사실만 표시하며 기존 분석 메뉴는 계속 사용 가능.
- 기존 deploy_monitor.yml, 정기 수집, repair/sanitize-recover, recovery journal, 데이터 검증과 ICO 유지. 새 시장 자료의 직접/백업 공개 검사도 기존 자동 재배포 감시 대상에 포함.

## 적용 후 점검
1. https://kdk0781.github.io/land/js/lab.html#market-intelligence
2. https://kdk0781.github.io/land/js/signal.html (지역 선택 및 상세 링크)
3. https://kdk0781.github.io/land/apt-index/market.json
4. https://kdk0781.github.io/land/deploy_status.json (version=2.9, files에 market.json)
5. https://raw.githubusercontent.com/kdk0781/land/realdash-index/release.json (marketSha)
6. https://kdk0781.github.io/land/js/signal.html#data-guard (기존 네 가지 수집·검증 지표 및 공개 검사)
7. APT INSIGHT 및 MY INSIGHT 기존 기능.
8. 2026-12-30 현재 3개월 기본 비교는 2026-09~11 vs 2026-06~08 (마지막 공개 월·현재 날짜에 따라 자동 산정).

## 테스트 결과
- Python 23개 단위 테스트 통과(정합성, 면적 예외, 404/백업 브랜치, 복구 계획, 시장 합계/해시).
- JS 회귀 및 UI 테스트 15종 + APT/MY/시장 분석 백업 경로 테스트 3종 통과. 실제 브라우저가 아닌 DOM harness 포함.
- 로컬 기존 스냅샷 266,003건, 13개월, 14,300개 단지, 1,024개 상세 파일을 생성. 시장 인덱스 247개 지역 범위, 290,442바이트; 배포 전 전체 파일 확인 및 공개 응답 모의 전수 검증 성공.
- 로컬 스냅샷은 현재 운영 최신 21개월 자료의 복제본이 아니며 해당 로컬 자료는 독립 검증된 전세 데이터 미포함. 시장 정상거래 및 전세 수치·기간 비교는 별도 fixture로 검증.
- YAML 및 Bash 구문 확인. 실제 Chromium 화면/인쇄 레이아웃 통합 테스트와 실운영 최신 자료, GitHub Actions의 자동 배포는 적용 후 확인 필요. 기존 수집·검증률을 강제 수정하지 않았습니다.
