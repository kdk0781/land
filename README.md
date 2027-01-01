# RealDash — v3.7.2 LOCATION RECOVERY & NEW MONTH GUARD

최신 설치 및 운영 순서는 [LOCATION_RECOVERY_NEW_MONTH.md](LOCATION_RECOVERY_NEW_MONTH.md)를 확인하세요. 기존 운영 데이터와 ico 폴더를 삭제하지 않습니다.

# RealDash — v3.6 SMART CONSULT

전국 아파트 매매·전세 실거래 분석 · GitHub Pages · 공공 API 수집/검증/복구.
운영 사이트: https://kdk0781.github.io/land/
저장소: https://github.com/kdk0781/land

이 문서는 기존 27개 버전별 설치·운영 안내를 대체하는 **현재 운영 기준 통합 안내**입니다. 구버전 문서의 과거 실행 방법, 통계, 정책 기준은 현재 동작과 다를 수 있습니다. 전체 이전 파일은 삭제 전 생성한 백업 브랜치와 Git 이력에서 확인할 수 있습니다.

## v3.6 — SMART CONSULT 설치 및 사용법

**현재 v3.5.2 정리 완료 저장소 위에 덮어쓰는 증분 ZIP입니다. 전체 파일을 삭제하지 마세요.**

1. ZIP을 해제하고 파일을 현재 land 저장소의 동일 경로에 추가/덮어씁니다. `data/`, `manifest.json`, `collection_status.json`, `ico/`, 기존 지도 설정과 API 키, 백업 브랜치 및 recovery 경로는 패키지에 포함하지 않으며 그대로 두세요.
2. 숨김 경로 `.github/workflows/data_pipeline.yml`도 반드시 교체하세요. 기존 수집·복구 단계는 그대로이며 SMART CONSULT 검증 3개가 추가됩니다. `repository_cleanup.yml`, `deploy_monitor.yml`는 기존 파일 유지.
3. 모든 업로드가 끝난 후 실행 중인 Actions가 종료되면 Settings → Pages → Source = GitHub Actions 상태로, **RealDash — Collect and Deploy → Run workflow → main → operation=deploy-guard** 실행. 정리 workflow apply를 반복할 필요 없습니다.
4. build, deploy, 공개 배포 검사가 성공해야 완료입니다. DATA GUARD에서 전체 매매·전세 수집/검증 상태를 확인하고 SMART CONSULT 열기 → 단지 검색 → 단지 선택 → 면적·계약월 → 분석하기를 테스트하세요.
5. 보고서는 인쇄/PDF 저장, 공개 분석은 링크 복사로 이용합니다. 매수 총비용은 직접 확인한 세금·보수·대출 등 값을 입력해야 합니다. 자동 세율, 대출 승인 또는 실제 호가 정보는 제공하지 않습니다.

### SMART CONSULT 기능 및 분석 기준
- APT INSIGHT, MY INSIGHT, SMART MAP, SMART MATCH에서 선택 단지와 면적을 상담 화면으로 전달합니다. APT/지도는 지원되는 기간도 전달합니다. 지역·단지 검색은 기존 검증 카탈로그 및 필요 상세 샤드를 사용하고 404/해시 불일치 시 기존 같은 manifest 백업 경로로만 복구합니다. 신규 데이터 수집/API 키가 필요 없습니다.
- 적정가격·협상 검토 범위: 동일 주소·단지·정확한 면적, 선택월의 정상 중개거래 5건 이상, 전국 매매 검증 완비 시 25~75분위 및 중위가를 산출합니다. 취소·직거래·유형 또는 해제여부 미확인 등 제외. 실제 매물가격, 거래 성사 가능성을 예측하지 않습니다.
- 종합 평가: 월평균 거래 활동 30%, 사분위 가격분포 30%, 거래월 비율 20%, 입력 검토가격의 중위가 초과폭 20%. 미입력 가격은 해당 항목 제외하고 가중치 재정규화합니다. 점수는 자체 참고척도이며 주거환경·미래수익성 평가가 아닙니다.
- 전세 위험 신호: 동일 월 중개 매매 3건 이상 및 독립 전세 계약 3건 이상을 충족한 최신 월에 중위 매매가격과 계약수 가중 전세가격을 비교합니다. 전국 양쪽 검증 완료 및 주소 확인 필요. 60/80/100% 구간은 참고 분류이며 보증금 안전성 판단 불가. 등기·채권·보증보험 별도 확인.
- 구매 비용: 모든 금액 만원, 고정금리 원리금균등을 가정한 월 원리금 계산. 미입력값은 계산하지 않으며 실제 세율/보수/금융 조건을 직접 확인 후 입력해야 합니다.
- 고객 상담: 자동 생성한 익명 키, 목적/예산/상태, 공개 단지·면적·기간만 로컬 브라우저에 최대 100개 저장. 수정/삭제 지원. 로그인/서버 동기화 없음. 공유 PC에서는 삭제 권장. 사무소명과 구매 비용은 현재 화면 및 선택 보고서에만 존재합니다.
- 공유 링크는 공개 단지 ID, 면적, 시작월, 종료월만 포함합니다. 예산, 검토가격, 비용, 상담키, 사무소명 미포함. 링크 열 때 최신 검증 자료로 다시 분석하므로 과거 보고서와 숫자가 변할 수 있습니다.
- 보고서 PRO: A4 프린트/PDF(브라우저 기능), CSV, 선택 비용 포함. 상담 개인정보는 공유/서버로 전송하지 않습니다. 다운로드·인쇄 결과는 사용자가 직접 관리합니다.
- 회귀 검증: Actions에서 핵심 계산 단위 테스트, 실제 DOM 이벤트 모의 테스트(공개·백업 경로), 기존 전체 테스트를 실행합니다. DEPLOY GUARD 필수 공개 경로 해시에 상담 HTML/JS/CSS가 추가되어 누락·변조 시 배포 검증이 실패합니다. 기존 자동 재배포·복구 로직은 변경하지 않았습니다.

> 이전 v3.5.2 정리 안내는 복구/운영 기록용으로 아래에 보존합니다. 이미 apply를 완료했다면 다시 실행하지 마세요.

## 1. 이전 v3.5.2 설치 기록 — 전체 삭제 금지

1. ZIP을 완전히 압축 해제하고 현재 land 저장소에 **포함된 파일만** 같은 경로로 업로드/덮어씁니다. 기존 저장소, data 폴더, ico 폴더를 삭제하거나 새 저장소로 교체하지 마세요.
2. 숨김 경로 .github/workflows/repository_cleanup.yml과 maintenance/ 파일들, README.md가 모두 반영되었는지 확인합니다. 웹 업로드에서 .github가 누락되면 GitHub 웹의 Add file → Create new file에서 정확한 경로로 YAML을 추가하세요. 기존 data_pipeline.yml, deploy_monitor.yml에는 변경 사항이 없습니다.
3. GitHub Settings → Pages → Build and deployment → Source = **GitHub Actions**를 유지합니다. 기존 API 키와 Kakao 지도 설정은 그대로 둡니다.
4. 다른 수집/배포 실행이 끝날 때까지 기다린 뒤 Actions → **RealDash — REPOSITORY CLEANUP** → Run workflow → main → operation=preview를 실행합니다. confirmation은 비워 둡니다. preview는 원격 백업·삭제·커밋·배포를 하지 않습니다.
5. 성공한 실행의 Summary에 정리 예정 경로, 용량, 기간별 수집/검증이 표시됩니다. 목록을 확인한 뒤 같은 워크플로에서 operation=apply, confirmation=CLEANUP, deploy_after=true를 설정하고 실행합니다.
6. apply는 다시 검증하고, 현재 main의 원격 백업 브랜치를 새로 만든 뒤 그 SHA가 일치하는 경우에만 삭제합니다. 설치 시점 대비 파일·소스가 바뀌었거나, 검증 미완료 또는 커밋 충돌이면 중단합니다. 보호 대상은 변경하지 않습니다.
7. 삭제만 포함하는 커밋을 정상 방식으로 push합니다(강제 푸시 없음). deploy_after=true이면 기존 data_pipeline.yml의 deploy-guard를 별도 실행 요청합니다. 요청 성공은 배포 성공과 다릅니다. 후속 Actions에서 최종 build, 독립 백업 공개, deploy, live 검증까지 성공인지 확인하세요. 요청이 실패하거나 큐에서 취소되었다면 다른 작업 종료 후 직접 deploy-guard를 실행합니다.

정리 workflow는 GitHub가 제공하는 GITHUB_TOKEN의 contents:write, actions:write 권한만 사용합니다. 별도 PAT나 새 MOLIT/Kakao 키는 필요 없습니다. 저장소 설정/브랜치 보호 규칙이 백업 또는 커밋을 막으면 중단합니다. 보호 규칙을 끄거나 force push 하지 마세요.

## 2. 정리 대상 및 보호 정책

### 삭제 대상: 기존 운영 미참조 데이터/페이지 10개

- trade.json, trade_gyeonggi_a.json, trade_gyeonggi_b.json, trade_incheon.json, trade_seoul.json
- kb.json, map.csv, convert_kb.py, 루트 signal.html, data/test.json

현재 서비스는 data/YYYYMM.json 및 배포 생성 인덱스를 사용합니다. 루트 signal.html만 정리합니다. 실제 LAND SIGNAL 및 DATA GUARD의 js/signal.html은 유지됩니다.

### 가이드 27개
루트의 이전 버전별 .md/.txt 안내서 27개를 현재 README로 통합합니다. 목록은 maintenance/cleanup-plan.json에 명시되어 있습니다. 삭제 리스트는 파일 내용 Git blob SHA 및 크기가 감사한 값과 같을 때만 허용됩니다. 이미 없는 파일은 건너뛰고, 수정된 파일은 삭제하지 않고 작업을 중단합니다. 새로운 가이드는 자동 삭제하지 않습니다.

### 절대 보호
- data/ 실제 월별 JSON 전부 (유일한 예외는 감사된 1바이트 data/test.json)
- manifest.json, collection_status.json, districts.json, apt_trade_data.csv
- recovery_archive/, recovery_state/, recovery_validation/, recovery_stage/, recovery_journal/ 등 모든 복구 폴더
- js/, css/, ico/ 전체, smart-map-seed/, tests/
- 기존 Python 수집/검증/복구 및 인덱스 빌드 스크립트
- 기존 .github/workflows/data_pipeline.yml, deploy_monitor.yml
- js/smart-map-config.js, GitHub Secrets/Variables, 사용자 브라우저 관심단지·알림 설정

정리 전 실제 저장된 월별 파일 SHA-256, 구조 및 지역별 원본 대조 증거를 재검사합니다. 2025년 4월~2026년 12월 전체 21개월이 포함되어야 하고, manifest에 새로운 기간이 늘어났다면 해당 검증 범위도 완전해야 합니다. 누락·검증 대기·수집 오류가 있으면 삭제하지 않습니다. 검증 후 변경된 모든 Git 경로가 명시된 삭제 대상뿐인지 확인하며, 보존 Git 객체의 SHA를 비교합니다. 신규 API 호출은 하지 않습니다.

정리 자체는 main의 현재 파일 목록 및 용량을 줄입니다. 백업 브랜치와 Git 이력은 그대로 남기므로 GitHub가 계산하는 전체 Git 저장소/역사 용량이 즉시 감소하는 것은 아닙니다. Git history rewrite나 백업 브랜치 삭제는 하지 않습니다.

## 3. 운영 및 자동 수집

Actions → RealDash — Collect and Deploy → Run workflow → main.

| operation | 사용 목적 |
| --- | --- |
| check-api | MOLIT_SERVICE_KEY 인증 확인(키를 로그에 표시하지 않음) |
| fast | 이번 달 매매 갱신, 정해진 잔여 복구 예산 내 복구 |
| collect | 최근 매매·전세 수집 |
| backfill | 과거 기간 전체 조회, from_month/to_month는 YYYYMM |
| repair | 미수집/검증대기 지역·월만 복구, 완전한 지역은 생략 |
| sanitize-recover | 2026년 12월(또는 지정 기간) 복구와 분석 면적 검증 |
| deploy | 수집 없이 기존 자료 검사/배포 |
| deploy-guard | 수집 없이 검증된 공개 인덱스 생성·백업·Pages 검증 |

매시간 매매 스케줄은 매시 17분(KST 시간 기준 분 동일), 일일 매매·전세 및 과거월 복구는 03:43 KST(UTC 18:43)에 예약됩니다. GitHub 스케줄 실행이 지연될 수 있습니다. 자동 배포 감시는 매시 07분/37분, 12월 복구 계획은 04:11/10:11/16:11/22:11 KST입니다. 작업이 대기 중이거나 실행 중이면 중복으로 수동 실행하지 않는 것이 좋습니다.

누락/실패는 DATA GUARD와 collection_status.json, manifest.json에서 확인합니다. check-api 성공은 전체 수집 완료와 같지 않습니다. 실패 또는 API 타임아웃 시 기존 검증된 스냅샷을 보존합니다. 복구 저널, 임시 스테이지, 복구 아티팩트, 보존 원본 및 검증 이력을 지우지 마세요. 100%는 해당 기간의 대상 지역별 공개 API 응답·저장/대조가 검증됐다는 뜻이며 신규 신고 지연, 정정, 미신고 거래까지 보장하지 않습니다.

## 4. 기능·데이터 해석

- RealDash: 최신 거래, 순위, 관심 조건, 실거래 검색. 정상/해제 여부와 계약일 기준을 구분합니다.
- LAND SIGNAL: 지역 흐름, 매매/전세 거래량, 리스트·격자. DATA GUARD와 분석/수집 상태가 분리되어 있습니다.
- DATA GUARD: 월별 수집률/검증률, 실패·대기 지역 및 실제 공개 파일 상태. 수집률과 배포 오류는 분리하여 확인합니다.
- MARKET LAB/MARKET INTELLIGENCE: 마감 월 비교, 지역별 가격·거래 변화, 보고서. 표본 부족은 별도 표시합니다.
- APT INSIGHT: 단지 및 면적별 시세, 단지 비교, 실거래 상세. MY INSIGHT: 관심 단지, 조회 기록, 저평가 참고, 가격 변동 알림 및 보고서. 브라우저에 저장하며 서버 계정과 자동 동기화하지 않습니다.
- DEAL INTELLIGENCE: 적정가격 참고, 신고가·신저가, 거래 활성도, 조건별 지도 탐색 및 상담 보고서. 감정평가/호가/수익 보장이 아닙니다.
- SMART MAP: 실제 행정구역 경계 히트맵, 지역 상세, 지도 확대/축소, 카카오 주소 확인 및 주변 비교. 경계는 2026-04-01 기준, 시군구 통합·단순화. 지도 위치는 확인된 지번이나 장소 중심점으로 건물 출입구와 다를 수 있습니다.
- SMART ALERT: 관심 단지 변동, 신고가·신저가, 거래량 변화, 사용자 조건. 현재 웹페이지가 열려 있을 때 브라우저 기준으로 확인하며 외부 문자/푸시 서버는 제공하지 않습니다.
- SMART MATCH: 지역·예산·면적·기간·최소 거래건수 조건, 점수 및 주변 가격 대비, 지도 연결, 맞춤 조건 알림·CSV·PDF 인쇄. 처음에는 지역 목록만, 선택한 시·도별 해시 파일을 필요할 때 로드합니다. 전국 호환 인덱스도 생성됩니다. 전국 검색은 전체 시도 파일을 내려받을 수 있습니다.
- 거래가격은 공개된 실거래 기반입니다. 전세는 확인된 단지·면적별 독립 계약수/보증금 집계로 개별 매매 물건과 일대일 대응하지 않습니다. 주소 미확인, 비정상 면적 등은 분석에서 제외될 수 있지만 원본 보존합니다.

## 5. API, 지도, 디자인

MOLIT_SERVICE_KEY: GitHub Settings → Secrets and variables → Actions → Repository secrets에서 관리. 새 키를 받아도 채팅/README/소스코드에 값을 올리지 말고 check-api에서만 상태를 확인하세요. 기존 키는 변경하지 않습니다.

카카오 지도: 기존 Kakao Developers 앱의 JavaScript 키, 허용 도메인 https://kdk0781.github.io, 카카오맵 활성화 상태를 확인합니다. js/smart-map-config.js는 기존 파일 그대로 사용합니다. 지도 SDK 실패 시 행정구역 경계 및 대표 지도/실거래 데이터 기능을 유지합니다. 유료 쿼터·API 키 설정은 계정에서 별도로 관리합니다. 이 정리 작업은 API 설정을 변경하거나 키를 출력하지 않습니다.

ico/는 모두 유지합니다(파비콘 및 애플터치 아이콘 포함). PC·모바일 반응형, 상단 메뉴, 하단 메뉴, 테마, 표/카드 UI와 기존 서비스 연결을 바꾸지 않습니다. **v3.5.2는 저장소 유지보수 릴리스이며 웹 화면은 기존 v3.5.1 디자인/버전 표기를 유지**합니다.

경계 출처: 통계청 SGIS(공공누리 제1유형), vuski/admdongkor(CC BY 4.0). 원본 https://github.com/vuski/admdongkor/tree/master/ver20260401 · 라이선스 https://creativecommons.org/licenses/by/4.0/ · 2026-04-01 경계의 시군구 통합/단순화 및 지역 라벨 정합화.

## 6. 배포·백업 검증

GitHub Pages Source = GitHub Actions. 정적 아티팩트만 Pages로 배포. realdash-index는 검증된 인덱스의 독립 백업, backup/realdash-v3.5.2-RUN-ATTEMPT는 이번 삭제 전 main 전체 트리의 Git 백업 브랜치입니다. 용도가 다르므로 둘 다 보존하세요.

인덱스 파일은 빌드 시 생성됩니다. apt-index/ 또는 smart-map/boundaries.json이 main 루트에 없는 것은 정상입니다. 공개 URL에서 확인합니다.

- https://kdk0781.github.io/land/deploy_status.json
- https://kdk0781.github.io/land/manifest.json
- https://kdk0781.github.io/land/collection_status.json
- https://kdk0781.github.io/land/apt-index/catalog.json
- https://kdk0781.github.io/land/apt-index/match-regions.json
- https://kdk0781.github.io/land/apt-index/match.json
- https://kdk0781.github.io/land/apt-index/market.json
- https://kdk0781.github.io/land/smart-map/boundaries.json
- https://raw.githubusercontent.com/kdk0781/land/realdash-index/release.json

Pages 경로의 검색·경계가 실패하면 동일 manifest/검증 SHA의 독립 백업에서 확인합니다. 해시가 다르거나 이전 자료면 현재 데이터로 사용하지 않습니다. 캐시에는 검증된 공개 자료만 보관하며 새로운 내용 해시가 생기면 갱신합니다.

## 7. 복구 방법(파일을 실수로 삭제한 경우)

정리 실행 Summary에 기록된 backup/realdash-v3.5.2-... 브랜치를 GitHub Branches에서 선택하면 삭제 전 파일을 볼 수 있습니다. 복구할 파일만 확인하여 현재 main에 다시 복사하거나, Git으로 다음처럼 필요한 경로만 복원합니다.

    git switch main
    git pull --ff-only
    # 아래 브랜치명과 경로를 실제 Summary 및 복원 대상에 맞게 변경하세요.
    git restore --source origin/backup/realdash-v3.5.2-RUN-ATTEMPT -- trade.json
    git add -- trade.json
    git commit -m "Restore selected legacy file"
    git push origin main

백업 시점 이후 새로 수집된 데이터를 보호하려면 main 전체를 예전 커밋으로 reset/force push하지 마세요. 백업 브랜치에서 해당 파일만 선택적으로 복원합니다. 구버전 안내서는 백업 브랜치 또는 이전 커밋에서 열람할 수 있습니다.

## 8. 정리 후 확인 체크리스트

- Repository Cleanup: preview 성공, apply 성공, backup branch SHA 확인, 삭제-only 커밋 성공
- Deploy-guard: build, verified index backup, deploy, live verification 및 delayed overwrite 검사 모두 성공
- DATA GUARD: 전체 기간 매매/전세 수집률과 검증률, pending 0, 월별 파일 오류 없음
- SMART MATCH, SMART MAP, APT/MY INSIGHT 및 기존 화면 정상
- 모바일/PC CSS, ico 및 기존 API 키 설정 유지

이번 감사 기준 main: f95da5cc5a5245e52d5d9384a689b9f7ea9f7ba3 (2026-12-31). 감사 목록: 기존 미사용 파일 10개 + 안내서 27개, 합계 51,961,809 bytes. 실제 삭제는 preview 결과를 기준으로 합니다. 삭제 후 신규 수집 스케줄에서 업데이트될 수 있는 거래 수치를 이 문서에 고정하지 않습니다.

## v3.7 SMART LOCATION

신규 설치 및 API 설정: [LOCATION_API_SETUP.md](LOCATION_API_SETUP.md). 기존 실거래 및 ico 유지, 입지 원본은 별도 파이프라인입니다.

## v3.7.1 LOCATION API RECOVERY

[의료 API 복구·진단 가이드](LOCATION_API_RECOVERY.md) — 기존 설정 유지.
