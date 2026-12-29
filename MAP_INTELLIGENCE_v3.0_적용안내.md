# RealDash v3.0 MAP INTELLIGENCE

## 적용 대상
v2.9 MARKET INTELLIGENCE가 정상 배포된 kdk0781/land main 브랜치에 덮어쓰는 변경분입니다.
기존 data/, manifest.json, collection_status.json, ico/, API 키, 복구 스크립트, 데이터 백업 브랜치는 절대 삭제하거나 ZIP의 파일로 교체하지 않습니다. ZIP에는 위 데이터·인증·ico 파일이 아예 없습니다.

## 적용 순서
1. ZIP을 압축 해제하고 GitHub 저장소 루트에 같은 폴더 구조로 병합합니다.
2. 일반 파일(index.html, 404.html, js/, css/, deploy_guard.py, tests/, 이 안내문)을 모두 먼저 업로드하고 .github/workflows/data_pipeline.yml도 같은 커밋으로 적용합니다. 웹 업로드 시 숨김 .github 폴더가 누락되지 않았는지 확인하세요. 가능하면 GitHub Desktop으로 한 번에 커밋·푸시하세요. 실행 중인 수집/복구가 있다면 완료 후 적용하세요.
3. Settings → Pages → Build and deployment → Source: GitHub Actions 유지.
4. Actions → RealDash — Collect and Deploy → Run workflow → Branch main → operation = deploy-guard → Run workflow. from_month 및 to_month는 공란. 기존 데이터로 인덱스와 정적 사이트를 재생성하고 공개 검증 및 기존 자동 복구를 진행합니다.
5. Actions의 build, deploy, 공개 검사 단계 완료 후 사이트를 새로고침합니다. 실패하면 오류가 있는 단계의 로그를 확인합니다. 100%가 유지된 기존 데이터는 다시 repair할 필요 없습니다.
6. https://kdk0781.github.io/land/js/map.html
7. https://kdk0781.github.io/land/js/signal.html#data-guard
   새 배포의 v3.0 표시, 지도 화면 정상, 전체 수집률·검증률, 단지 목록/상세 파일 검사를 확인합니다.

## 지도 기능
- 17개 시·도 대표 지점에 시장 변화율 표시. 빨강 상승/증가, 파랑 하락/감소, 초록 보합, 회색 자료 확인 대기.
- 마감 계약월 기준 1개월/3개월 비교, 매매·전세 가격 및 거래량 지표 4종, 60㎡ 미만/60~85㎡/85㎡ 초과.
- 시·도 선택 → 시·군·구 히트맵 색상 목록 → 단지 검색. 지도 대표 지점에 위치선을 연결해 표시합니다.
- 실거래 수치는 기존 검증된 market.json/catalog.json/해시 기반 상세 파일 사용. 현재 manifest와 일치하지 않으면 실패 표시. 기존 독립 공개 백업 경로 자동 사용.
- 지역 시세 보고서 링크는 지역·면적 구간·비교 기간을 MARKET LAB에 전달합니다.
- 단지 검색은 이름·지역·지번으로 검색하고, 선택 시 해당 해시 검증 상세 파일만 불러옵니다. 정확한 면적·시작/종료월, 최근 정상 매매가, 최근 월평균 전세가, 같은 달 전세가율·차액, 월별 매매/전세 가격과 계약 수, 정밀 분석 및 MY INSIGHT 보고서 링크 제공.
- 모바일용 2줄 공통 메뉴, 카드형 리스트, 화면 폭에 맞는 필터와 가로 스크롤 표. 기존 다크/라이트 및 ico 참조 유지.
- 기본은 외부 네트워크에 의존하지 않는 위치 개략도. '실제 배경 지도 표시'를 누르면 OpenStreetMap 공개 타일 4장을 표시하고 © OpenStreetMap contributors 출처를 표시합니다. 외부 지도 장애 시 분석과 검색은 계속 작동합니다. 정책: https://operations.osmfoundation.org/policies/tiles/
- 기존 데이터에는 위경도가 없어서 단지의 정확한 지도 핀, 실제 시군구 경계 폴리곤, 확대·이동 기능을 구현하지 않았습니다. 단지 주소 지도를 열면 카카오맵 검색 결과로 이동하며 결과 위치는 외부 서비스에서 확인해야 합니다. 지도는 부동산 매물/호가 서비스가 아닙니다.

## 검증
로컬 JS 테스트: 신규 지도 계산/마커, 지역 이동, 면적/기간, 단지 상세, 정상/백업/해시 불일치 차단, 타일 실패, 기존 MARKET LAB/APT/MY/LAND SIGNAL/DATA GUARD 테스트 통과.
Python 단위테스트 23개 통과. 기존 테스트 자료(14,300 단지, 상세 파일 1,024개)의 전체 배포 봉인 및 8개 상세 공개 표본/36개 필수 파일 검사 통과. 운영 GitHub에 적용하기 전 테스트 자료 기준이며 운영 데이터 수집률을 변경하지 않습니다.
실제 브라우저 바이너리가 로컬 환경에 없어 PC/모바일 시각 렌더링 및 실제 외부 OSM 타일 접속은 미확인입니다. 배포 후 사이트에서 확인해야 합니다.

## 운영 확인 목록
- [ ] 상단 및 footer MAP INTELLIGENCE 메뉴와 v3.0 표시
- [ ] 전국 17개 시·도, 서울 → 중랑구 등 지역 선택
- [ ] 4개 지표 선택 시 색상과 값 변경, 표본 부족은 회색
- [ ] 실제 배경 지도 표시 및 OSM 출처, 지도 없이도 분석/검색 정상
- [ ] 단지 검색 → 정확한 면적 선택 → 매매·전세 및 월별 내역
- [ ] 단지 정밀 분석·MY INSIGHT 및 지역 보고서 버튼 연동
- [ ] 모바일 메뉴, 다크/라이트, 화면 넘침 여부
- [ ] DATA GUARD 수집률 및 검증률 100%, 자동 복구 잔여 0, 공개 배포 검사 통과
- [ ] 기존 단지 검색, 관심단지, 실거래 시세표, LAND SIGNAL, MARKET LAB 정상

주의: 수집률 100%는 지역·월 API 기준입니다. 아직 신고되지 않은 계약, 정정·해제는 이후 반영될 수 있습니다. 가격 비교는 구성효과를 보정하지 않은 실거래 분석입니다.
