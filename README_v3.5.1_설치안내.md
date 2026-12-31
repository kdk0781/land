# RealDash v3.5.1 — DEPLOY STABILITY & PERFORMANCE

## 설치 (GitHub land 저장소에 덮어쓰기)
1. 다운로드한 ZIP을 완전히 압축 해제합니다.
2. 기존 land 저장소 루트에서 같은 경로의 파일만 덮어씁니다. `.github/workflows` 안의 두 YAML 파일도 반드시 반영하세요. ZIP 안의 숨김 폴더를 누락하지 마세요.
3. 기존 `data/`, `manifest.json`, `collection_status.json`, `recovery_*/`, `ico/`, `js/smart-map-config.js` 및 GitHub Secrets는 **삭제·초기화·교체하지 마세요.** 이 패치에 포함되지 않았습니다.
4. GitHub > 저장소 Settings > Pages > Build and deployment > Source를 **GitHub Actions**로 확인합니다. 기존 Deploy from a branch (legacy)는 자동 아티팩트 공개와 충돌할 수 있습니다. 이 패치는 계정 설정을 임의로 변경하지 않습니다.
5. 한 번의 커밋/푸시로 파일을 반영합니다. 이미 실행 중인 수집·배포가 있다면 끝날 때까지 기다립니다. 자동 push 배포가 끝나거나 실행되지 않았다면 Actions > RealDash — Collect and Deploy > Run workflow > main > operation: **deploy-guard** > Run workflow.
6. 이번 패치는 수집을 강제로 실행할 필요가 없습니다. deploy-guard는 기존 검증 데이터로 인덱스를 재생성합니다. 완료 후 빌드, 백업 공개 검사, deploy 및 최종 검증이 모두 성공했는지 확인합니다.
7. 사이트에서 SMART MATCH, SMART MAP, DATA GUARD를 새로고침합니다. 기존 브라우저 관심단지·알림 저장값은 건드리지 않습니다.

## 개선
- 지역 목록 17개와 시도별 내용 해시 파일을 생성합니다. SMART MATCH는 선택한 시도만 로드하고 전국 선택 시 17개를 제한 병렬 로드합니다. 전국 인덱스는 호환용으로 그대로 생성합니다.
- 공개 파일은 SHA-256 확인 후 Cache Storage에 보관하며 일정 개수 이상 정리합니다. 내용 해시가 바뀌면 다시 내려받습니다. 캐시가 불가능한 브라우저는 네트워크 방식으로 동작합니다. APT/MY 등 기존 페이지도 공용 단지 목록·상세 캐시를 사용합니다.
- 배포 본 경로가 404이면 검증된 realdash-index 브랜치의 불변 커밋에서 동일 manifest 및 해시의 지역/경계 파일을 찾습니다. 오래된 거래 데이터를 현재 자료로 표시하지 않습니다. DATA GUARD는 백업 정상 여부와 Pages 전체 배포 여부를 별도로 표시합니다.
- 배포 검증에서 모든 지역 인덱스와 경계 파일을 확인하고, 재배포 전 main 최신 커밋과 Pages 설정을 검사합니다. 백업 비강제 푸시 충돌은 제한적으로 재시도합니다. legacy 설정에서 정기 감시의 반복 배포 요청은 제한하되 실거래 복구는 유지합니다.
- 실물 경계 246개(17개 시도 포함)를 초기 seed로 제공. 빌드에서 원본과 동일한 지역 라벨 해시 및 포함 파일 SHA-256을 확인 후 사용합니다. 지역 라벨이 바뀌면 원본 다시 생성 또는 검증 백업으로 처리합니다. 실패 시 기존 대표 위치 지도 유지; 실제 경계 없음 상태를 정상 경계로 표시하지 않습니다.
- 경계 출처: 통계청 SGIS (공공누리 제1유형), vuski/admdongkor (CC BY 4.0), 2026-04-01 경계. 원본: https://github.com/vuski/admdongkor/tree/master/ver20260401 — 시군구 합치기·단순화 및 기존 RealDash 지역 라벨 정합화. https://creativecommons.org/licenses/by/4.0/
- UI 스타일, 기존 검색 및 추천 조건·분석 및 저장 기능은 유지. 버전 표기와 데이터 전달 상태 안내만 변경.

## 확인할 공개 경로
- https://kdk0781.github.io/land/deploy_status.json
- https://kdk0781.github.io/land/apt-index/catalog.json
- https://kdk0781.github.io/land/apt-index/match.json
- https://kdk0781.github.io/land/apt-index/match-regions.json
- https://kdk0781.github.io/land/smart-map/boundaries.json
- https://raw.githubusercontent.com/kdk0781/land/realdash-index/release.json

지역 목록의 각 path는 빌드에서 생성되는 내용해시 파일입니다. 배포하기 전에 ZIP에 없는 것이 정상입니다. DATA GUARD에서 21개월 매매/전세 수집 및 검증률과 별개로 배포 상태를 확인하세요.

## 검증
기준 저장소 main: dec81510407ad7f3a6c8ae7e028d5c056d375a7d. 공개 39,515개 단지 / 17개 시도 자료로 분할 및 검색 동일성 확인. 지역 목록 7,374 bytes, 기존 전국 catalog + match 약 12.5MB(원본 비압축 기준); 지역 파일은 125,608~2,774,635 bytes. 새 검색 시 선택 지역 파일만 로드합니다. 실제 브라우저 속도는 네트워크·캐시·기기에 따라 달라집니다. 실행 중 로컬/원격 실제 GitHub Pages 배포는 수행하지 않았습니다.
