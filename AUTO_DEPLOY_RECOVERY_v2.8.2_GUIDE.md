# RealDash v2.8.2 AUTO DEPLOY RECOVERY

## 적용 방법
1. 기존 저장소를 백업하거나 최신 main을 내려받습니다.
2. ZIP을 풀고 내부 파일/폴더를 저장소 최상위(index.html이 있는 위치)에 병합합니다. ZIP 이름과 동일한 상위 폴더를 통째로 올리지 마세요.
3. .github/workflows/data_pipeline.yml 및 deploy_monitor.yml 두 파일 모두 교체합니다. 웹 업로드에서 숨김 폴더가 누락되지 않게 주의; 가능하면 GitHub Desktop에서 한 번의 커밋으로 올립니다.
4. 기존 data/, manifest.json, collection_status.json, ico/, css/, recovery* 및 수집·검증 스크립트는 삭제하거나 덮어쓰지 않습니다. 이번 ZIP은 이 파일들을 포함하지 않습니다. 이전 v2.8.1까지의 파일들이 설치되어 있어야 합니다.
5. Settings → Pages → Source는 GitHub Actions를 유지합니다. 단지 백업 브랜치 realdash-index를 Pages Source로 선택하지 않습니다. 관리자 설정이나 API Secret을 임의로 변경하지 않습니다.
6. Actions → RealDash — Collect and Deploy → Run workflow → main → operation: deploy-guard → Run workflow. from_month/to_month는 비워둡니다. 이전 작업이 진행 중이면 종료 후 실행합니다.
   - 이 모드는 실거래 수집 API를 호출하지 않으며 main 데이터에는 Git push하지 않습니다.
   - 단지 인덱스 공개를 위해 realdash-index 전용 브랜치를 생성·갱신합니다. 기존 main과 독립적으로 저장되며 force push하지 않습니다.
   - 현재 Actions의 GITHUB_TOKEN contents:write 권한으로 수행하며 별도 PAT나 API 키는 불필요합니다. 저장소 정책에 의해 해당 브랜치 작성이 차단된 경우 해당 정책을 관리자가 확인해야 합니다.

## 작동 방식
- 검증된 manifest와 월별 데이터에서 단지 목록/상세 파일을 새로 생성합니다.
- 전체 상세 파일 및 필수 UI 파일의 해시·길이·단지 ID·거래 건수 및 면적 일치를 검증한 뒤 deploy_status.json을 생성합니다.
- Pages 아티팩트 배포 전 공개 인덱스와 manifest만 realdash-index 전용 브랜치에 기록합니다. 단지 데이터 커밋 SHA를 가리키는 release.json 포인터를 별도 커밋에 저장합니다. 같은 데이터면 기존 백업을 재사용하고, 다른 데이터일 때만 새 커밋을 생성합니다. 과거 SHA 참조가 유지되도록 기록을 보존합니다(장기적으로 보조 브랜치 용량 증가 가능).
- GitHub Pages 직접 배포를 우선합니다. Pages 설정 API 오류/legacy 응답만으로 인덱스 생성·업로드를 차단하지 않고, 실제 configure/deploy 및 공개 요청 결과를 확인합니다. 다만 실제 Pages Source가 legacy이면 공식 배포가 거절될 수 있으므로 Settings의 GitHub Actions 설정은 여전히 필요합니다.
- APT INSIGHT/MY INSIGHT 공통 로더는 Pages에서 단지 목록을 우선 읽습니다. 404, JSON 오류 또는 manifest 불일치 시 고정 공개 저장소의 raw.githubusercontent.com 복구 경로를 시도합니다. 백업 manifest의 SHA-256과 현재 공개 Pages manifest가 일치해야만 사용하며, catalog SHA와 상세 파일 내용 주소 해시를 검사합니다. 다른 기간 데이터/손상된 자료는 사용하지 않습니다. 복구 경로에서는 검색어 및 관심 단지 정보를 서버에 전송하지 않습니다.
- Pages 상세 파일만 404일 때에는 정확히 같은 해시의 백업 상세 파일만 사용합니다.
- 직접 경로 공개 검사 실패 시 최신 main 여부를 확인하고 동일 아티팩트를 1회 재배포합니다. 다른 main 커밋이 있으면 구버전 배포를 중단합니다.
- DEPLOY GUARD Monitor는 매시간 07분 및 37분(UTC/KST 분 동일)에 양쪽 공개 상태를 검사하며, 오류 시 수집·배포 작업이 없는 경우 deploy-guard만 요청합니다. GitHub 스케줄은 지연될 수 있습니다.

## 실행 결과 확인
Actions → 해당 실행 Summary:
- build의 DEPLOY GUARD — seal verified static artifact 성공
- AUTO DEPLOY RECOVERY — publish verified index on separate branch 성공
- Confirm public fallback index 성공
- deploy의 DEPLOY GUARD — verify live site and delayed overwrite 또는 Verify recovered public deployment 성공
- DEPLOY GUARD final result: 정상 배포 확인 또는 자동 재배포 복구 완료
- 본 경로가 실패했어도 백업 확인 성공이라면 인덱스 대체 경로는 사용할 수 있습니다(단, v2.8.2 화면이 실제 사이트에 반영되었고 공개 manifest와 일치하는 경우). 워크플로 전체는 본 경로가 해결되지 않으면 실패 상태로 남습니다.
- 반대로 Pages 직접 검사가 성공해도 백업 검사 실패라면 이중화 검증 미완료로 남겨 다음 감시에서 재시도합니다.

운영 확인 링크:
- https://kdk0781.github.io/land/apt-index/catalog.json (본 경로 HTTP 200)
- https://kdk0781.github.io/land/deploy_status.json (본 경로 HTTP 200, version=2.8.2)
- https://raw.githubusercontent.com/kdk0781/land/realdash-index/release.json (백업 포인터 HTTP 200)
- https://kdk0781.github.io/land/js/apt.html (단지 검색, 상세, 최대 4단지 비교)
- https://kdk0781.github.io/land/js/my.html (관심 단지, 가격 확인, 조회 기록, 저평가 분석, 보고서)
- https://kdk0781.github.io/land/js/signal.html#data-guard (수집/검증 4개 지표 및 배포 검사 별도 확인)

정상 배포 시 DATA GUARD 표시는 "공개 배포 검사 통과"입니다. 본 경로 실패 + 복구 경로 확인 성공일 때 "Pages 전체 배포 확인 필요 · 독립 복구 경로 사용 가능"이라고 표기하며 성공으로 위장하지 않습니다. 배포 파일 상태와 원본 데이터 수집률은 별개입니다.

모니터 최초 수동 검증: Actions → RealDash — DEPLOY GUARD Monitor → Run workflow(main). 기존 작업이 종료된 후 실행합니다. 배포 문제만 해결하려는 경우 data repair를 실행할 필요는 없습니다.

## 테스트 결과 (제작 환경)
- 기존 저장소 로컬 데이터(운영 최신 21개월 전체의 복제본은 아님)로 14,300개 단지/1,024개 상세 파일 생성 및 전수 아티팩트 검사 성공.
- Python 16개 단위 테스트(배포 식별·해시·404/재시도·Git 브랜치 격리·기존 커밋 재사용 포함) 성공.
- JavaScript 기존 기능 회귀 테스트 12종 성공. 실제 화면 이벤트 핸들러 기반 APT 및 MY 테스트는 정상·백업 경로 모두 성공.
- 정상 Pages, catalog 404, 상세 404, 양쪽 오류, 해시 변조, 백업/공개 manifest 불일치, 안전하지 않은 경로 테스트 완료.
- 두 workflow YAML 및 모든 run 블록 Bash 구문 검사 완료.
- 실제 GitHub Pages 배포, GitHub raw CDN 전파, 모니터 스케줄 실행은 사용자 저장소 적용 이후 검증 필요. 원본 데이터 수집률 100%를 새로 조사한 것이 아니며 기존 수집률 계산 코드는 그대로 보존합니다.
- v2.8.2 로더의 복구 URL은 요청하신 공개 저장소 kdk0781/land에 제한됩니다. 저장소를 이관하거나 비공개로 변경하는 경우 별도 설정이 필요합니다.

GitHub 공식 참고: https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site
GITHUB_TOKEN으로 푸시한 커밋은 브랜치 기반 Pages 빌드를 자동 시작하지 않으므로 백업 브랜치는 raw 공개 파일에만 사용하며 공식 Pages 배포와 구분합니다.
