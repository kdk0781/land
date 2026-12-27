# RealDash v2.2 — LAND SIGNAL + DATA GUARD
기반: 보관된 RealDash_v2.1_Live_Update.zip, land-main.zip, v2.0 스냅샷 형식. 현재 운영 GitHub 저장소에 직접 접속하거나 변경하지 않았습니다.

## 적용 (데이터 보호)
1. 현재 GitHub 저장소의 최신 파일을 백업합니다.
2. 압축을 풀고 **js/signal.html, js/signal-core.js, js/signal-ui.js, css/signal.css** 4개를 저장소의 같은 경로에 추가합니다. tests/test_signal.cjs는 선택이며 검증에 권장합니다.
3. 보관된 v2.1과 현재 index.html이 동일하다면 이 ZIP의 index.html로 교체합니다. 이후 별도 변경이 있었다면 index.html 전체를 덮어쓰지 말고, 기존 탭바 안에 다음 1줄만 넣습니다.

```html
<a class="rd-btn" style="text-decoration:none;white-space:nowrap;display:inline-flex;align-items:center;gap:4px" href="js/signal.html"><span>◈</span> LAND SIGNAL</a>
```

4. 기존 data/, manifest.json, collection_status.json, fetch_data.py, update_all.py, .github/workflows는 교체하거나 삭제하지 않습니다. 최근 복구 데이터 보존이 최우선입니다.
5. 기존 v2.1 워크플로는 index.html/css/**/js/** 변경 시 배포하며, 배포 산출물에도 css/와 js/ 폴더를 복사합니다. 메인 브랜치에 커밋 후 Actions 배포가 성공했는지 확인합니다. 필요시 operation=deploy 실행(기존 데이터 재배포, 수집 없음).
6. 웹사이트 상단 LAND SIGNAL 링크 또는 기존 사이트 주소 뒤 js/signal.html로 접속합니다.

## 포함된 기능
- 기존 시세표와 별도 화면으로 운영(기존 메뉴·계산기·관심 단지 유지).
- DATA GUARD: manifest 월 연속성, 수집지역 보유/최근 성공 범위, 최신월 3시간 갱신 경고, 전세 보유, collection 상태, 건수 불일치. 월별 파일 검사 및 전체 검사(단계적 요청, SHA-256 앞 16자리 + 행 형식/건수/지역 경계 확인). 암호화 API를 사용할 수 없으면 해시 미확인 표시.
- 복구 안내 복사: 이상 월 기준 기존 collect/backfill 실행법 안내(자동 호출 아님).
- 주간 비교: 종료일을 정해 7일 / 직전 7일 계약일을 비교. 기본 종료일 오늘(KST) - 35일 또는 최신 공개 계약일 중 이른 값. 해제 미확인과 취소는 유효 집계에서 제외; 자료 누락/지역 수집범위가 확인되지 않으면 증감률 표시 안 함. 기간당 각 5건 이상일 때만 계산.
- 90일 기준 기간 최고/최저: 비교 기준 시작부터 당일 이전, 적어도 정상 중개 거래 3건의 동일 단지(단지 ID 우선, 아니면 이름+지번)·동일 면적. 같은 날 거래끼리 순서 가정하지 않음. 과거 범위 누락 시 비교 안 함.
- 계약 해제 건수는 계약일 기준; 해제 발생일/정정 변경 로그는 제공하지 않음.
- 기존 관심 단지(realdash.watch.v2) 필터, 이름/지역 조건, 고객용 텍스트 복사, 조건 링크, 인쇄/PDF, 지역별 CSV. 관심 목록 자체는 기기 내 저장이므로 공유 링크에서는 제외.
- 접속 중 2분마다 manifest 확인, 변경 시 재분석. 닫힌 브라우저에서는 동작하지 않음.
- 전세가율은 매매 행과 기존 월별 매칭 전세가격의 비율 중위값이며 동일 주택 실제 전세가격 또는 전체 전세시장 지표가 아님. 표본 수가 충분한지 확인 필요.

## 제외/추후 개발
서버 백그라운드 감시, 이메일·푸시, GitHub Actions 실행 로그 자동 연동, 정정의 신뢰할 수 있는 이전/이후 스냅샷, 계정/결제 및 서버 저장 공유는 포함하지 않았습니다. 매월 실제 수집 상태 및 감지 규칙은 운영 데이터로 다시 검증해야 합니다. 현재 데이터의 API 토큰이나 개인 정보는 이 패치에 포함하지 않았습니다.

## 테스트
- node tests/test_signal.cjs
- node --check js/signal-core.js && node --check js/signal-ui.js
- v2.0 보관 데이터 13개월 266,003건을 SHA-256 및 데이터 형식 검사로 확인했습니다.
- 브라우저 실행 환경에 Chromium 바이너리가 없어 실제 모바일/데스크톱 렌더링 테스트는 완료하지 못했습니다. 적용 후 첫 로드, 필터, 복사, 인쇄와 실제 서버 자료를 확인하세요.
