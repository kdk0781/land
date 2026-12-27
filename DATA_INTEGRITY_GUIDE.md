# RealDash v2.6.3 — DATA INTEGRITY
## 설치 (기존 GitHub 저장소 위에 덮어쓰기)
1. 기존 Actions 실행이 모두 끝났는지 확인합니다. 저장소를 백업합니다.
2. ZIP 압축을 풀어 `land` 저장소 루트에 파일을 동일 경로로 업로드합니다. **.github/workflows/data_pipeline.yml 포함**.
3. 기존 `data/`, `manifest.json`, `collection_status.json`, `ico/`, `districts.json`, `district_rules.py`, `recovery_stage/`, `recovery_journal/`, `recovery_archive/`, `recovery_state/`, `recovery_validation/`, 원본 CSV를 삭제하지 마세요. ZIP은 이를 포함하지 않으므로 업데이트 파일만 교체합니다.
4. GitHub Actions → RealDash — Collect and Deploy → Run workflow → operation=check-api → Run workflow.
5. check-api 로그의 서울 종로(11110), 광주 동구(12210), 광산구(12330), 목포(12110), 순천(12150)의 매매·전세 응답 결과를 확인합니다. 키는 로그에 출력하지 않습니다. 0건 샘플은 실패로 표시되므로 원인을 확인합니다.
6. operation=repair, from_month 및 to_month 비워두고 실행합니다. 202504부터 현재월까지 미수집/원본 검증 대기 지역을 자동 탐색합니다. 처음에는 기존 완료 데이터도 신규 증거가 없으므로 재조회합니다. API 호출량 및 45분 수집 시간 제한으로 **한 번에 끝나지 않을 수 있습니다**. 이전 수집분과 체크포인트를 보존하며, 다음 repair/nightly schedule에서 계속 진행합니다. 실행 중 중복 실행은 피합니다.
7. 특정 기간을 먼저 확인하려면 repair / from_month=202602 / to_month=202603 또는 202607~202612로 설정합니다. 그 후 기간 입력 없는 repair를 실행합니다.
8. DATA GUARD (js/signal.html#data-guard)에서 공개 수집률과 원본 검증률, 월별 0건 시·도, 기존 자료 교체 대기 상태를 각각 확인합니다. 100%는 모든 설정된 지역·월에서 원본 대조를 마쳤고 공개된 경우에만 표시됩니다. 아직 신고되지 않은 거래, 원천 API 오류까지 보장하지 않습니다.

## 확인된 변경 원인
행정안전부 2026.7.1. 행정기관 및 관할구역 변경 공지 (2026.6.19., 게시물 127039):
https://www.mois.go.kr/frt/bbs/type001/commonSelectBoardArticle.do?bbsId=BBSMSTR_000000000052&nttId=127039
광주광역시·전라남도 기존 법정동 코드 폐지 및 전남광주통합특별시 코드 신설.
신설 27개 시·군·구 코드 목록 참고:
https://land.netfilcker.com/legal-dong/1200000000/
공식 API 조회는 법정동 코드 앞 5자리와 계약월로 수행:
https://www.data.go.kr/data/15126468/openapi.do
https://www.data.go.kr/data/15126474/openapi.do
이전 소스는 구 29/46 코드만 사용했으며 0건 응답을 수집 성공으로 기록하였습니다. 새로운 12xxx 코드를 먼저 사용합니다. 2026년 7월 이전 계약월은 신코드 0건일 경우 구코드도 시도합니다. 두 코드의 데이터를 단순 합산하지 않아 중복을 만들지 않습니다. 기존 역사적 지역별 비교와 기존 월의 저장 경계 보존을 위해 광주/전남 구 지역명과 내부 키는 유지하며, 실제 요청 코드는 districtSlices[code].tradeAudit.queryCode / rentAudit.queryCode에 기록됩니다. 실제 API에서 반환된 데이터의 최신 상태는 사용자의 인증 키를 이용한 Actions 실행 후 확인할 수 있습니다.

## DATA INTEGRITY 검증 원칙
- 매매/전세 별도 수집, 기존 데이터 보존, 실패 플래그와 원본 대조 증거 분리.
- API totalCount/페이지 반복·누락 검사, 계약월/응답 지역 검증, 저장 건수 및 해시 검증.
- 0건 응답과 20% 이상 급감 시 독립 재조회; 기존 0건 전환 또는 50% 초과 감소는 원본 보존. 심각한 감소 또는 계속되는 API 0건은 수동 확인이 필요할 수 있습니다.
- 시·도 전체 0건은 정상으로 승인하지 않고 재수집 대상 유지.
- 전월세 원본 건수 = 전세 계약 + 월세 계약; 전세 = 매매 연결용 집계에 들어간 계약 + 주소 정보 부족 계약. 실제 개별 전세 계약 목록을 새로 게시하는 기능은 아닙니다. 지번 부족 계약은 별도 개수로 표시합니다.
- 기존 SMART VALIDATION과 durable recovery (per-service journal, backup artifact, Git 충돌 보존)를 유지합니다.
- 공개 매매/전세 수집률과 별도로 2025.04~현재월 원본 검증률 집계. 비공개 복구 단계는 공개 완료로 산정하지 않습니다.

## UI
- LAND SIGNAL: 주간 거래 비교, 지역별 리스트/격자, 검색/정렬, 신고가/최저가, 리포트 유지.
- DATA GUARD: 기존 링크 유지, 동일 HTML에서 별도 화면 모드로 전환하여 지역별 거래량 중복 제거. 수집률 및 원본 검증률, 월별 상태와 0건 시·도 표시.
- RealDash / LAND SIGNAL / MARKET LAB / DATA GUARD 공통 푸터: 서비스 메뉴, 공식 출처, 안내, 버전, 맨 위로 이동. 라이트/다크 공통 스타일과 모바일 그리드.
- ico 폴더의 기존 파일은 변경하지 않습니다. 기존 확인된 favicon.ico, favicon-32.png, apple-touch-icon.png 경로 유지.

## 검증
로컬 모의 API 기반 Python 테스트 44개 통과, 기존 JS 테스트 6개 및 신규 화면 분리 테스트 통과. 실제 국토부 API 인증·회수 데이터, GitHub 배포 및 모바일 실브라우저 렌더링은 서버 적용 후 확인 필요합니다. 네트워크/브라우저 제한으로 실브라우저 테스트를 완료하지 못했습니다.
