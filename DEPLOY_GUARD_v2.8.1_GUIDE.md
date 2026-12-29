# RealDash v2.8.1 — DEPLOY GUARD

## 목적
v2.8의 MY INSIGHT 화면은 공개됐지만 apt-index/catalog.json이 HTTP 404로 응답한 상태였습니다. RealDash #251 성공 이후 기본 pages-build-deployment #214/#215 실행 기록이 있어 후속 배포가 인덱스 없는 결과물을 공개했을 가능성이 높습니다. 관리 설정 및 내부 로그는 직접 확인하지 못했으므로 원인을 확정하지는 않습니다. 기존 수집률과 검증률은 정상으로 확인됐습니다.

## 적용 방법 (기존 v2.8 위에 덮어쓰기)
1. GitHub Settings → Pages → Build and deployment → Source를 **GitHub Actions**로 확인합니다. https://github.com/kdk0781/land/settings/pages
   Deploy from a branch는 사용하지 마세요. 새로운 Pages 템플릿 Workflow를 생성할 필요 없습니다.
2. ZIP 압축을 풀고 폴더 구조 그대로 main 브랜치에 덮어씁니다. 가능하면 한 번의 커밋으로 모든 파일을 적용하세요. 여러 번 업로드하면 중간 상태에서 실행된 Actions가 실패할 수 있습니다.
3. 특히 숨김 폴더 .github/workflows/data_pipeline.yml과 신규 .github/workflows/deploy_monitor.yml을 빠짐없이 적용합니다. 중복 별도 배포 Workflow를 만들지 마세요.
4. 자동 push 실행이 끝날 때까지 기다린 후 Actions → RealDash — Collect and Deploy → Run workflow → Branch main → operation **deploy-guard** → Run workflow.
5. build/deploy 완료, Deploy 작업의 마지막 DEPLOY GUARD final result와 Job Summary 확인. 단순 deploy-pages 성공은 공개 상태를 보장하지 않습니다.
6. https://kdk0781.github.io/land/apt-index/catalog.json 의 JSON 표시 및 https://kdk0781.github.io/land/deploy_status.json 의 version 2.8.1 확인.
7. https://kdk0781.github.io/land/js/my.html 에서 단지 검색, 관심 등록, 최근 조회, 가격 확인, 보고서 확인.
8. https://kdk0781.github.io/land/js/apt.html 에서 단지 검색 및 상세 분석 확인.
9. https://kdk0781.github.io/land/js/signal.html#data-guard 에서 기존 수집률/검증률과 신규 공개 배포 점검 패널 확인.
10. RealDash — DEPLOY GUARD Monitor는 매시 UTC 07분/37분 자동 감시하며 수동 실행도 가능합니다.

deploy-guard는 Git에 이미 저장된 원본에서 정적 사이트 아티팩트만 다시 생성합니다. MOLIT API 요청, 복구 백업 적용, update_all 재생성, Git push를 하지 않습니다. 기존 수집 작업은 collect/fast/repair/backfill을 사용합니다.

## 보존 대상
- fetch_data.py, update_all.py, recovery_* 코드, data_integrity.py, smart_validation.py, build_apt_index.py, district_rules.py, districts.json
- data/, manifest.json, collection_status.json, recovery_state/, ico/
- 기존 CSS와 서비스 JS, 관심 단지 브라우저 저장 방식, 아이콘 경로.
ZIP은 업데이트 파일만 포함하므로 기존 파일을 삭제하지 마세요. deploy_status.json과 apt-index/는 Actions의 생성물이며 ZIP에 넣거나 저장소에 직접 커밋하지 않습니다.

## 동작 방식
### 배포 전
- 소스 API에서 build_type=legacy이면 관리자 변경 안내 및 배포 중단. workflow이면 진행. 필드 미제공 시 경고 후 공개 URL 검증 진행.
- 필수 HTML/JS/CSS/manifest/존재하는 기본 ico 파일 검사.
- catalog 단지 ID, 계약월, 상세 파일 전체 매핑, 중복 및 경로 검사.
- 전체 상세 파일 SHA-256과 단지별 거래 건수·면적 매핑 검증.
- manifest 계약월/원본 해시와 catalog 일치 검사, 기존 build_apt_index.py 원본 스냅샷 검증 유지.
- deploy_status.json 생성: 버전, Git 커밋, Actions run ID/attempt, 빌드 시각, 전체 단지 수, 파일별 해시·크기, 상세 파일 전체 목록. artifact-verified는 배포 전 검사 상태이며 온라인 성공을 의미하지 않습니다.
- 새 main 커밋이 존재할 경우 오래된 아티팩트 공개를 방지하고 최신 실행을 기다립니다.

### 배포 후
- 실제 공개 Pages URL에서 marker가 현재 실행의 SHA-256과 일치하는지 검사.
- catalog, manifest, 필수 HTML/JS/CSS, 포함된 기본 ico 파일 HTTP 200 및 해시 검사.
- 상세 파일은 공개 서버 부하를 줄이기 위해 검사당 최대 8개 표본(시간대별 변경)을 검사. 배포 전에는 전체 검사.
- 검사 도중 marker 교체를 감지하며 성공 후 40초 뒤 재확인.
- 404, 전파 지연, 해시 불일치 시 최대 4회 확인. 여전히 실패하면 Source와 main 커밋을 다시 확인하고 기존 검증된 아티팩트로 재배포 1회.
- 재배포도 실패하면 Workflow를 실패로 표시. 정기 감시로 새 읽기 전용 복구 실행 요청 가능.

### 정기 감시
- 매시간 두 번(UTC 07분/37분, GitHub의 스케줄러 지연 가능) 공개 사이트를 검사.
- 공개 파일과 현재 main 원본 파일 해시를 대조.
- 이상을 두 번 확인 후, 기존 수집/배포 작업이 진행·대기 중이지 않고 main이 변경되지 않은 경우 deploy-guard 실행 요청.
- realdash-pages concurrency 유지, 감시는 독립 concurrency 사용. 활성 작업 검사와 dispatch 사이의 경합 가능성은 남아 있으며 GitHub 대기열 정책에 의해 대기 실행이 교체될 수 있습니다.
- 복구 실행 요청 성공과 실제 복구 성공은 별개. 최종 공개 검증 결과 확인 필수.
- 외부 기본 Pages Workflow는 이 concurrency를 따르지 않으므로 Source를 올바르게 설정하는 것이 필수입니다.

## 권한 및 한계
기존 GitHub 자동 GITHUB_TOKEN 사용. API 키/별도 PAT 추가 불필요. 감시 Workflow는 contents read/pages read/actions write(기존 Workflow 실행 요청)만 부여. 배포 Workflow는 기존 권한 유지, deploy job은 contents read/pages write/id-token write 지정.
Pages 설정을 자동 변경하지 않습니다. GitHub 문서상 설정 변경은 Pages write뿐 아니라 Administration write 권한을 요구하므로 상시 관리자 토큰을 추가하지 않는 방식을 선택했습니다. legacy 경고 시 사용자 관리 설정을 한 번 변경해야 합니다.
GitHub 환경 보호 규칙, 조직 권한, 외부 서비스 장애는 별도의 사용자 조치가 필요할 수 있습니다. 공개 검증은 점검 시점 및 일부 상세 표본 기준이며 외부 서비스 문제의 절대적인 재발 방지를 보장하지 않습니다.
공식 문서:
- https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site
- https://docs.github.com/en/rest/pages/pages
- https://docs.github.com/en/actions/concepts/security/github_token

## 테스트
- Python 신규 13개 테스트: 정상, catalog/marker 404, 오래된 marker, 상세 누락/해시 손상, manifest 불일치, 저장소 변경, 후속 덮어쓰기, 재시도 복구, 지속 실패, Pages legacy/workflow, 안전하지 않은 경로.
- 과거 로컬 테스트 자료 14,300 단지 / 1,024 상세 파일 전체 seal 및 공개 검사 로직 검증. 운영 데이터 39,484개 단지를 새로 배포한 것이 아닙니다.
- APT INSIGHT, MY INSIGHT, DATA GUARD, LAND SIGNAL, MARKET LAB 기존 회귀 테스트 통과.
- GitHub Actions YAML 파싱, JS/Python 문법 검사. 실제 GitHub 배포 및 권한은 사용자 설치 후 첫 실행에서 확인해야 합니다.
