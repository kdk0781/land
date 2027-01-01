# RealDash v3.7.2 — LOCATION RECOVERY & NEW MONTH GUARD

## 적용 전
- 현재 운영 저장소: https://github.com/kdk0781/land
- 운영 사이트: https://kdk0781.github.io/land/
- v3.7.1 위에 덮어쓰는 **증분 패치**입니다. 저장소 전체 삭제 금지.
- data/, recovery_* 경로, location-data/, location-sources.json, manifest.json, collection_status.json, ico/, 기존 지도 API 설정 및 Secrets는 포함하지 않으며 그대로 유지됩니다.
- ZIP에 포함된 파일만 동일 경로에 추가/교체하세요. 숨김 폴더 .github/workflows의 두 YAML도 반드시 반영하세요. 여러 파일을 한 번의 커밋으로 업로드하는 것이 좋습니다.

## 적용 후 실행 순서
1. 기존 실행이 끝날 때까지 기다립니다. Settings → Pages → Source는 GitHub Actions 유지.
2. Actions → RealDash — Collect and Deploy → Run workflow (main) → operation=new-month-repair, from_month=202612, to_month=202612.
   - 기존 검증/복구 로직으로 2026년 12월의 누락 또는 재검증 대기 지역을 대상으로 실행합니다. 마지막 점검 당시 매매 코드 43760, 46830, 48270, 50110이 대기였습니다. 실제 대상은 최신 상태를 읽어 자동 결정합니다.
   - 성공·배포 후 DATA GUARD의 이전 21개월 수집/검증률이 모두 100%인지 확인합니다.
   - 날짜 입력을 비우면 KST 기준 직전 월을 선택합니다. 새벽 기존 일일·시간별 수집은 그대로 유지하고 매월 1~7일 14:11 KST에 직전 월 복구를 별도로 실행하도록 예약합니다. GitHub 스케줄은 지연될 수 있습니다.
3. Actions → RealDash — LOCATION GUARD → Run workflow (main) → operation=location-check-api (선택, 10행 사전 연결 점검).
4. 같은 워크플로에서 operation=location-repair, budget=100, medical_pages=200 실행.
   - HIRA 복구 아티팩트 조회 및 검증 → 기존 전국 체크포인트 이어받기 시도 → 전국 조회가 진전 없이 실패하면 시·도 분할 수집으로 전환.
   - 중단 시 남은 체크포인트부터 다음 실행에서 이어받습니다. 35분 세션 예산, 개별 요청 45초 시간 제한, 최대 3회 재시도. 호출 단계별 시간 제한이므로 실제 실행 시간은 여유가 필요합니다. medical_pages는 논리적 페이지 요청 상한이며 재시도/전환 단계는 추가 호출할 수 있습니다.
   - 완료 전에는 실패 또는 진행 중 표시가 정상일 수 있습니다. 아티팩트 및 상태 기록 후 종료 코드 2로 보고합니다. 마지막 정상 공개 스냅샷은 보존됩니다.
5. 자동으로 요청되는 Collect and Deploy(deploy-guard) 실행이 끝날 때까지 기다립니다. 필요 시 별도로 deploy-guard 실행.
6. 확인:
   - https://kdk0781.github.io/land/location-data/manifest.json
   - https://kdk0781.github.io/land/js/location.html#location-guard
   - https://kdk0781.github.io/land/js/signal.html#data-guard
   - LOCATION GUARD 최신 Actions Artifacts에 hira-checkpoint-* 파일이 존재하는지 확인.

## 의료 복구 기준
- 전국 수집은 기존 500행 설정 및 저장된 페이지를 우선 재사용합니다. 전국 첫 페이지/건수가 일치하지 않으면 이어붙이지 않습니다. 이전 세대는 previous/에 한 세대 보존하며 이전 Actions 아티팩트도 그대로 유지합니다. 새 체크포인트 아티팩트 보관기간 30일, 정상 이어받기 기준 수집 시작 후 3일 이내.
- 지역 분할은 심평원 병원정보서비스의 sidoCd(시·도) 필터를 활용합니다. 기본 200행, 사전 조회 오류 또는 같은 지점 반복 타임아웃이면 100행으로 해당 지역만 재시작합니다.
- 지역별 ID/응답 지역 일치, 원본 건수/페이지 수/해시, 중복 및 좌표 검증을 유지합니다. 모든 17개 지역을 수집한 뒤 독립 전국 totalCount와 전체 고유 ID 수를 비교하고 각 지역 첫 페이지와 건수를 다시 확인합니다. 필터 무시, 지역 코드 변화, 중복, 원본 불일치, 최종 전국 조회 실패 시 공개하지 않습니다.
- 전국 기존 체크포인트 45,500건과 지역 분할 수집 건수는 **별개**입니다. 지역 분할 방식으로 전환되면 기존 전국 페이지와 섞지 않아야 중복/누락을 방지할 수 있습니다. 새로운 지역별 누적 수치가 더 낮게 표시될 수 있지만 기존 아티팩트는 보존됩니다.
- 원본 건수 일치 및 좌표 기준 충족 전까지 전국 수집·검증 100%로 표시하지 않습니다. 좌표 제외가 있으면 기존 partial 상태 및 제외 수치를 표시합니다. 데이터 제공자의 원본은 갱신될 수 있어 영구적으로 고정된 건수를 보장할 수 없습니다.
- API 키 변경, 추가 API 신청, location-sources.json 수정은 필요하지 않습니다(이전 HIRA 설정 유지). API 연결이 여전히 실패하면 최신 # 실행 로그와 진단 코드 확인.

## NEW MONTH GUARD
- 기존 21개월 등 과거 누적과 이번 계약월의 수집률/검증률을 별도로 표시합니다. 현재 월은 Asia/Seoul 기준으로 결정합니다.
- 기존 전국 검증 및 원본 대조 방법, 거래 0건 확인 대기 규칙을 변경하지 않습니다. 신규 월 0건은 100%로 간주하지 않습니다.
- 월별 표가 비어 있거나 분모 불일치, 누락 월이 있으면 해당 기간 미확인으로 표시합니다. 기존 전체 KPI와 월별 상세 표는 그대로 유지됩니다.
- 신규 파일 JS/CSS는 기존 DEPLOY GUARD 필수 공개 경로에 포함되어 배포 검증 대상이 됩니다.

## 검증 범위
- 로컬 모의 XML 테스트로 인증/타임아웃, 지역별 이어받기, 중복, 필터 불일치, 전국 총량 불일치, 체크포인트 조작 및 이전 세대 보존을 확인.
- KST 월 경계, 기존 월/신규 월 분리, 누락·분모 불일치 및 복구 명령 인수 테스트.
- 실제 공공 API 호출·GitHub Actions 실행·전체 기존 저장소 데이터에 대한 검증은 사용자의 등록 키와 실제 저장소 적용 후 확인해야 합니다. 이 ZIP은 실거래 데이터나 의료 데이터 자체를 생성하거나 고쳐 쓰지 않습니다.
- API 공식 출처: 건강보험심사평가원 병원정보서비스 https://www.data.go.kr/data/15001698/openapi.do ; 코드 검증 참고 https://opendata.hira.or.kr/
