# RealDash v2.6.1 — DURABLE RECOVERY

기존 v2.6 Nationwide History 위에 덮어쓰는 패치입니다. HTML, CSS, JS, data, ico, 기존 CSV, API Secret은 포함하지 않으며 삭제하지 않습니다.

## GitHub 적용 순서

1. 현재 실행 중인 수집이 끝날 때까지 기다립니다. 저장소의 현재 main을 다운로드해 별도 보관하면 안전합니다.
2. 이 ZIP을 압축 해제하고 저장소 루트에 병합합니다. GitHub 웹 업로드 또는 Git으로 적용 가능합니다.
3. 다음 파일 5개를 **같은 커밋**으로 추가/교체합니다. 숨김 폴더 `.github`를 반드시 포함하세요.
   - `fetch_data.py` (교체)
   - `recovery_journal.py` (추가)
   - `recovery_backup.py` (추가)
   - `.github/workflows/data_pipeline.yml` (교체)
   - `tests/test_durable_recovery.py` (추가)
   - 이 안내 파일은 선택 사항입니다.
4. 기존 `ico/`, `data/`, `recovery_stage/`, `manifest.json`, `collection_status.json`, HTML, CSS, JS는 삭제하거나 교체하지 마세요.
5. Settings → Actions → General에서 워크플로의 저장소 쓰기 권한이 허용되는지 확인합니다. 기존 `MOLIT_SERVICE_KEY` Secret은 변경하지 않습니다. Pages Source는 기존 GitHub Actions 설정을 유지합니다.
6. 자동 push 배포 완료 후 Actions → RealDash — Collect and Deploy → Run workflow를 실행합니다.
   - operation: repair
   - from_month: 202504
   - to_month: 202604
   - 이후에도 잔여 지역이 있으면 같은 조건으로 재실행하거나 날짜를 비워 전체 기간 자동 복구합니다. 최근월은 별도 collect/fast 또는 자동 스케줄을 이용합니다.
   - 이전 v2.6에서 이미 저장·커밋된 `recovery_stage/`는 그대로 이어받습니다.

## 보호 방식

- 매매 API 전체 페이지가 검증된 후 지역 체크포인트를 디스크에 원자적 저장합니다. 전세도 별도 성공 직후 저장합니다. 전세에서 실패해도 매매를 다시 호출하지 않습니다.
- 중단 시 `recovery_journal/YYYYMM/`에 완료된 지역 및 남은 작업이 남습니다. 다음 실행에서는 원본 해시를 검증하고 완료된 작업을 건너뜁니다.
- 2025년 4월부터 2026년 4월까지의 기존 CSV 유래 월은 검증 완료 전까지 공개 원본을 보존합니다. 부분 결과는 `recovery_stage/`에 저장합니다.
- 45분 소프트 수집 한도, 55분 수집 단계 제한, 110분 전체 build 한도로 백업 및 커밋 시간을 확보합니다. 장기 과거 복구는 여러 회에 걸칠 수 있습니다.
- 커밋 이전 Actions Artifacts에 변경 파일과 삭제 기록, 기존/신규 SHA-256 해시를 묶은 `realdash-recovery-실행ID-시도번호`를 업로드합니다(30일 보관 요청). 다음 실행에서 적용하지 못한 백업을 먼저 찾아 처리합니다.
- 최신 main을 다시 받아 수집 데이터만 적용하므로 수집 도중 사용자 HTML/CSS/JS/ico 커밋이 들어와도 덮어쓰지 않습니다. 푸시는 최대 5번 재시도합니다. force push는 하지 않습니다.
- 동일 데이터 파일을 다른 작업이 별도로 바꿨다면 자동 덮어쓰지 않습니다. 원본/백업을 모두 유지하며 충돌 경로를 로그에 표시합니다. 이 경우 해당 파일을 비교해 수동 병합해야 합니다. 해결 전에는 후속 자동 복원이 중단될 수 있습니다.
- `recovery_state/`는 적용한 백업 ID 기록입니다. 임의 삭제하지 마세요. `recovery_journal/`, `recovery_stage/`, `recovery_state/`는 Pages 공개 사이트로 복사하지 않습니다. `ico/`는 기존 그대로 복사합니다.
- GitHub Runner 강제 종료, 전체 작업 취소 또는 Artifact 업로드 자체의 실패 시 아직 원격 저장되지 않은 작업은 보장되지 않습니다. 이미 main/Artifacts에 기록된 작업은 유지됩니다. 적용 이전 실행에서 커밋·백업되지 않은 결과는 이 패치가 소급 복원하지 못합니다. Artifact 보관기간/저장용량 및 권한은 저장소 설정의 영향을 받습니다.

## 적용 이후 확인 항목

- Actions에서 **Restore unpublished recovery backups**, **Prepare recovery backup before any Git push**, **Upload recovery safety backup**, **Commit verified data with safe retry** 단계가 성공인지 확인합니다.
- 작업 Summary에서 Artifacts에 realdash-recovery-... 항목이 생성되는지 확인합니다.
- 최신 `collection_status.json`의 attemptedAt, state, checkpointMonths, recovery.pendingTrade, recovery.pendingRent를 확인합니다.
- 기존 100% 월은 수집률이 유지되어야 합니다. 과거 월은 stage가 채워질수록 잔여 작업이 감소합니다. 모든 월이 검증된 공개 MOLIT 파일로 전환되고 매매/전세 pending 각각 0인지 확인하여 전체 기간 100%를 판정합니다.
- 사이트 파비콘, LAND SIGNAL, DATA GUARD, MARKET LAB 화면을 확인합니다.
- 오류가 나면 실패 단계의 상세 로그와 최신 collection_status.json 화면을 제공해 주세요. API 키 원문은 공유하지 마세요.

## 오프라인 검증

기존 v2.6 Python 테스트 19개 + 신규 중단/재개 및 충돌·손상 검증 4개, 총 23개 통과. 실제 MOLIT 키 및 GitHub Actions 원격 실행은 사용자 적용 후 확인해야 합니다.
