# RealDash v2.8.3 DATA SANITIZER & RECOVERY

## 설치
1. 현재 main을 백업합니다. 이 ZIP은 v2.8.2 설치 저장소용 덮어쓰기 패치입니다.
2. ZIP 내부 파일과 폴더를 기존 저장소의 index.html이 있는 최상위에 병합합니다. 파일만 교체하고 기존 폴더를 통째로 삭제하지 마세요.
3. 숨김 폴더 .github/workflows/data_pipeline.yml 및 deploy_monitor.yml 둘 다 교체합니다. 여러 번 업로드하지 말고 가능하면 GitHub Desktop에서 한 번의 커밋/push로 적용합니다.
4. data/, manifest.json, collection_status.json, ico/, css/, 기존 recovery* 폴더, fetch_data.py, update_all.py, 데이터 검증 모듈은 보존합니다. ZIP에 데이터나 ico를 포함하지 않았습니다. 기존 디자인·메뉴·저장 브라우저 관심 단지 기능 유지.
5. Settings → Pages → Source: GitHub Actions 유지. realdash-index는 별도 공개 인덱스 백업 브랜치이며 Pages Source로 지정하지 않습니다. 기존 MOLIT_SERVICE_KEY Secret은 수정하지 않습니다.
6. 업로드 직후 실행되는 작업이 종료될 때까지 기다립니다.
7. [Actions](https://github.com/kdk0781/land/actions/workflows/data_pipeline.yml) → RealDash — Collect and Deploy → Run workflow → main → operation **sanitize-recover**, from_month/to_month 모두 빈 값 → Run workflow.
   - 기본 복구 대상은 202612입니다. 내부적으로 기존 repair 엔진의 월별 복구를 호출합니다.
   - 필요 시 시작/종료월을 202612로 직접 입력해도 같습니다. 다른 기간은 기존 repair 또는 backfill을 이용하세요.
   - 이미 수집·검증된 서비스는 재수집하지 않습니다. 12월 매매 256개가 모두 미검증이고 전세 완료라면 매매만 복구합니다.
   - 이전 수집 백업 복원 → 누락/검증 대기 재요청 → 체크포인트 보존 → 검증 및 main 저장 → 면적 정리 인덱스 생성 → 이중 공개 검증 순서입니다.
   - API 인증, 한도, 네트워크, 원본 응답 검증 오류가 남으면 부분 완료로 기록합니다. 이때 100%라고 표시하지 않습니다.
8. API 수집 없이 인덱스만 복구하려면 기존 deploy-guard를 사용합니다. check-api는 인증 오류 시 별도로 확인하세요.

## DATA SANITIZER
- 이전 실행 #264의 catalog 면적 오류는 단지 인덱스의 허용 범위(0 < 면적 < 10000㎡) 검사에서 발생했습니다. 정확한 원본 오류값은 Actions 상세 로그 또는 해당 원본 월별 데이터에서 확인해야 합니다.
- 숫자가 아닌 값, NaN/Infinity, 0/음수, 10000㎡ 이상, 소수점 2자리 반올림으로 범위를 벗어나는 값을 분석 인덱스에서만 제외합니다. 정상 면적은 기존과 동일하게 2자리로 처리합니다. 원본 월별 스냅샷, 수집률, 검증률, 해시를 변경하지 않습니다. 정상 범위를 넘어서는 실제 거래 가능성이 있어도 임의의 숫자로 보정하지 않습니다.
- 매매 원본 입력 = 인덱스 등록 + 제외, 전세 주소·보증금·건수 기준의 독립 집계 입력 = 등록 + 제외. 전세 제외는 그룹 수와 계약 수를 기록합니다. 검증 대기 전세 및 주소 미확인 자료는 이전과 같이 별도 단지 인덱스 범위 밖입니다.
- catalog.json → sanitization.months / totals, Actions Summary → DATA SANITIZER 월별 제외 건수, deploy_status.json → sanitization 전체 합계.
- 전체 상세 데이터의 단지 ID, 해시, 월별 분석 건수, 면적, 원본 매매 건수 및 manifest 수집·검증 상태를 검사해야 배포 인덱스를 생성합니다. 비정상 면적 제외는 전국 원본 수집·검증률 100%와 별개이며, 원본 면적 오류를 정정했다고 주장하지 않습니다.
- APT INSIGHT, MY INSIGHT(보고서 및 CSV 포함), DATA GUARD 공개 검사에 제외 건수 또는 이전 버전 보고서 미확인 표시를 추가했습니다.

## 자동 복구
- 기존 v2.8.2 Pages 우선 / 동일 manifest의 독립 인덱스 백업 / 파일 해시 검사 / 재배포를 유지합니다. main 및 realdash-index의 자료를 강제로 덮어쓰지 않습니다.
- DEPLOY GUARD Monitor는 07/37분에 양쪽 공개 경로를 검사합니다. 추가로 04:11, 10:11, 16:11, 22:11 KST마다 202612 수집·검증 대기를 점검합니다. 남아 있으면 진행 중인 수집/배포가 없는 경우 sanitize-recover를 요청합니다. 완료 시 이 추가 복구는 요청하지 않습니다. 수동 Monitor 실행도 같은 계획을 확인할 수 있습니다.
- GitHub 스케줄 지연·작업 중복 방지에 따라 건너뛸 수 있습니다. API 및 GitHub 정책에 의해 복구가 제한될 수 있고 100%를 보장하지 않습니다. 기존 정기 fast/collect/repair 수집은 그대로 유지되므로 최신월 재수집 실패로 상태가 다시 대기로 바뀔 수도 있습니다.
- 백업 전용 브랜치는 raw.githubusercontent.com에서 현재 공개 manifest와 정확히 일치할 때만 사용합니다. 실제 GitHub Pages Source가 Actions가 아니거나 GITHUB_TOKEN의 브랜치 쓰기 정책이 차단되어 있으면 해당 설정 확인 필요.

## 확인할 항목
1. Actions build → DATA SANITIZER 요약 / seal verified static artifact / publish verified index on separate branch / Confirm public fallback index.
2. Actions deploy → 공개 검사 통과 또는 자동 재배포 복구 완료.
3. https://kdk0781.github.io/land/apt-index/catalog.json (HTTP 200 및 sanitization)
4. https://kdk0781.github.io/land/deploy_status.json (HTTP 200, version 2.8.3)
5. https://raw.githubusercontent.com/kdk0781/land/realdash-index/release.json (HTTP 200)
6. https://kdk0781.github.io/land/js/apt.html 및 https://kdk0781.github.io/land/js/my.html (검색·상세·비교·관심 단지·보고서)
7. https://kdk0781.github.io/land/js/signal.html#data-guard (원본 수집률 및 검증률 네 가지 + 배포 상태 별도)
8. https://kdk0781.github.io/land/manifest.json 과 collection_status.json: 202612 매매/전세 expected=256, fresh=256, rentFresh=256, tradeVerified=256, rentVerified=256, failed/rentFailed=0, pendingTrade/pendingRent=[] 확인. 전체 계약월별 대상 지역 수는 다를 수 있으므로 전체 비율 계산은 각각 expected 합계를 기준으로 합니다.

## 제작 환경 검증
- Python 단위 테스트 20개 통과(비정상 면적, 원본 해시, 제외 건수, 보고서 불일치, 256개 복구 계획, 404 복구, 백업 브랜치 격리).
- 로컬 기존 스냅샷 266,003건으로 단지 14,300개 / 상세 1,024개 생성 및 전체 파일 검사 통과. 이 자료는 운영 최신 21개월 전체의 사본이 아니며 검증된 독립 전세 실데이터를 포함하지 않습니다. 전세 면적 필터는 별도 합성 fixture로 검증했습니다.
- JS 기능 회귀 및 정상/404 백업 경로 UI 테스트, workflow YAML/Bash 문법 검사.
- 실제 Chromium 브라우저 통합 테스트는 실행 파일 누락으로 완료되지 않았습니다. DOM 테스트로 동작 확인했습니다.
- 실제 사이트의 배포 200 응답, 국토부 API 256개 재수집 완료, 전체 100%는 사용자 저장소에서 적용 후 확인해야 합니다.
