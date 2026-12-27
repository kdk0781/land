# RealDash R 파비콘 적용 가이드

v2.6 전국 수집·복구 버전과 동일한 RealDash 파란색(#285fc9) 및 흰색 R 브랜드 아이콘입니다.
Chrome/Edge 등 브라우저 탭에는 ICO/PNG, iOS 홈 화면에는 Apple Touch Icon이 사용됩니다.

## 적용 순서
1. 현재 repair 및 Pages 배포가 끝날 때까지 기다립니다. 수집 중에는 main을 수정하지 않는 것이 좋습니다.
2. 기존 HTML 파일을 백업합니다. 이 ZIP은 v2.6의 HTML에 아이콘 링크만 추가한 패치입니다.
3. ZIP을 풀어 css 폴더의 favicon.ico, favicon-32.png, apple-touch-icon.png를 land 저장소 css/ 폴더에 업로드합니다.
4. 기존 v2.6을 그대로 사용 중이라면 index.html, js/signal.html, js/lab.html을 같은 경로에 덮어씁니다.
   직접 HTML을 수정한 경우에는 아래 세 줄만 기존 head 안에 추가하고 덮어쓰지 마세요.
5. Commit changes → Pages 배포 확인 → Ctrl+F5(또는 시크릿 창/탭 재열기).
   파비콘 캐시는 일반 새로고침으로 바로 바뀌지 않을 수 있습니다.
6. 아이콘 주소 https://kdk0781.github.io/land/css/favicon.ico 로 게시 여부를 확인합니다.

## 직접 적용: index.html
```html
<link rel="icon" type="image/x-icon" href="css/favicon.ico?v=1">
<link rel="icon" type="image/png" sizes="32x32" href="css/favicon-32.png?v=1">
<link rel="apple-touch-icon" sizes="180x180" href="css/apple-touch-icon.png?v=1">
```

## 직접 적용: js/signal.html 및 js/lab.html
```html
<link rel="icon" type="image/x-icon" href="../css/favicon.ico?v=1">
<link rel="icon" type="image/png" sizes="32x32" href="../css/favicon-32.png?v=1">
<link rel="apple-touch-icon" sizes="180x180" href="../css/apple-touch-icon.png?v=1">
```

기존 v2.6 workflow는 css 폴더 전체를 Pages에 게시하므로 추가 workflow 수정이 필요 없습니다.
다만 업로드 후 새 배포는 필요합니다. data/, recovery_stage/, manifest.json, API 키 및 수집 코드는 변경하지 않습니다.

## repair 종료 후 확인
- Actions: build 및 deploy 결과, collection-report, SMART RECOVERY Summary
- https://kdk0781.github.io/land/collection_status.json : attemptedAt, mode, state, recovery.pendingTrade / pendingRent
- https://kdk0781.github.io/land/manifest.json : 2025.04~2026.04 전국 수집 및 2026.05 이후 완료 유지
- https://kdk0781.github.io/land/js/signal.html#data-guard : 공개 확인 매매·전세 수집률, 복구 대기 월, 오류 월
- 남은 작업이 있으면 동일한 repair / 202504 / 202604 설정으로 재실행. 호출 한도 초과라면 한도 초기화 이후 실행.
- 모든 과거 월이 실제로 공개 완료된 경우에만 전체 기간 100%로 판단합니다.
