# RealDash v2.5 · Unified UI

## 적용 대상
기존 v2.4 MARKET LAB 및 v2.3.1 SMART RECOVERY가 적용된 land 저장소.
이 ZIP은 화면 업데이트용 패치이며 전체 저장소가 아닙니다.

## 적용 순서
1. GitHub land 저장소 main 브랜치의 기존 index.html, js/lab.html, js/signal.html을 백업합니다.
2. ZIP을 풀고 폴더 구조를 유지해 파일을 저장소 루트에 병합합니다.
   - index.html : 교체
   - js/lab.html, js/signal.html : 교체
   - css/suite.css, js/suite.js : 추가
   - tests/test_suite.cjs, DESIGN_UNIFIED_GUIDE.md : 추가 (선택)
3. Commit changes 후 Actions에서 기존 배포 성공을 확인합니다.
   필요한 경우 기존 배포 전용 방식으로 배포합니다.
   이 패치만으로 수집을 다시 실행하거나 API 키를 변경할 필요는 없습니다.
4. 사이트에서 Ctrl+F5를 누르고 공통 상단 메뉴, 각 기능, 테마 버튼을 확인합니다.

## 변경 내용
- RealDash 공통 브랜드와 상단 메뉴, 현재 페이지 강조.
- 모바일에서 줄바꿈 가능한 탐색 메뉴, 통일된 카드, 버튼, 색상 및 다크/라이트 테마.
- DATA GUARD는 LAND SIGNAL 내의 기존 점검 영역으로 직접 이동.
- 기존 기능 및 데이터 파이프라인 유지. data/, manifest.json, fetch_data.py,
  update_all.py, .github/workflows/ 등은 포함하지 않음.
- DATA GUARD에 2026년 5월부터 현재 한국 시간 기준 월까지의 공개 manifest
  월·지역별 매매/전세 수집률 추가. 대상 기간 중 미확인 월이나 메타데이터가
  있으면 해당 지표는 미확인으로 표시. 실패/대기 지역을 반영하며
  100% 미만은 절삭해 100%로 표시되지 않게 함.
- 이전 형식의 전세 데이터는 rentFresh가 없으면 rentAvailable과 rentFailed를
  기준으로 표시하고 해당 기준을 안내합니다.
- 수집률은 지역별 API 수집 성공 메타데이터이며 모든 거래의 신고·반영
  완전성이나 실시간 수집을 보증하지 않습니다.

## 확인 방법
- https://kdk0781.github.io/land/
- https://kdk0781.github.io/land/js/signal.html
- https://kdk0781.github.io/land/js/lab.html
- https://kdk0781.github.io/land/js/signal.html#data-guard
- 로컬 테스트: node tests/test_suite.cjs
- 기존 프런트엔드/Signal/Lab 테스트도 실행하여 회귀 점검 가능.

실제 GitHub Pages의 최신 배포 상태 및 브라우저 렌더링은 이번 패치 제작 환경에서
확인할 수 없었습니다. 배포 후 특히 모바일, 테마 전환 및 수집률 확인이 필요합니다.
