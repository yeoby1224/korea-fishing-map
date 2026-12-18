# 전국 바다낚시·금지구역 지도 — 웹 배포용 패키지

전국 연안 **1,435곳**(낚시 포인트 110 · 낚시금지 169 · 출입통제 121 · 2027년 어항구역 금지예정 1,029 · 확인 필요 6)을
한 장의 해도에서 찾아보는 정적 웹사이트입니다. 서버·데이터베이스·외부 스크립트가 필요 없어
무료 정적 호스팅에 그대로 올리면 바로 동작합니다.

**현재 배포 주소:** https://yeoby1224.github.io/korea-fishing-map (GitHub Pages, 공개 상태)

## 들어 있는 파일

| 파일 | 역할 |
| --- | --- |
| `index.html` | 사이트 전체(HTML·CSS·JS·데이터 포함, 1.5MB). 외부 CDN·폰트·API 호출 없음 |
| `favicon.svg` | 브라우저 탭 아이콘 |
| `apple-touch-icon.png` | 홈 화면에 추가할 때 쓰는 180×180 아이콘 |
| `og-image.png` | 카카오톡·SNS 공유 카드 이미지(1200×630) |
| `README.md` | 이 설명 |

## 배포하기

압축을 풀면 나오는 파일들이 **사이트 루트**가 되도록 올리면 됩니다. `index.html`이 맨 위에 있어야 합니다.

**Netlify (가장 간단)**
1. https://app.netlify.com/drop 접속 → 이 폴더를 통째로 끌어다 놓기
2. 주소가 바로 나옵니다. 원하는 주소로 바꾸려면 Site settings → Change site name

**Cloudflare Pages**
1. Cloudflare 대시보드 → Workers & Pages → Create → Pages → Upload assets
2. 폴더를 끌어다 놓고 Deploy. 빌드 명령은 비워 둡니다.

**GitHub Pages**
1. 저장소를 만들고 이 폴더의 파일을 올립니다(브랜치 `main`, 루트)
2. Settings → Pages → Source: `Deploy from a branch` → `main` / `(root)` → Save
3. 1~2분 뒤 `https://<아이디>.github.io/<저장소>/` 에서 열립니다.

> 파일 이름은 그대로 두세요. `index.html`이 아니면 첫 화면이 뜨지 않습니다.

## 배포한 뒤 한 가지만 손보면 좋습니다

`index.html`의 `<head>`에서 아래 세 줄이 실제 주소로 되어 있으면 공유 카드와 검색 결과가 더 정확해집니다.
(현재 파일은 `https://yeoby1224.github.io/korea-fishing-map/` 기준으로 맞춰 두었습니다. 주소를 바꾸면 이 세 줄도 같이 바꾸세요.)
(상대 경로 `./`, `og-image.png`로도 동작하지만, 일부 메신저는 절대 주소만 읽습니다.)

```html
<link rel="canonical" href="https://yeoby1224.github.io/korea-fishing-map/">
<meta property="og:image" content="https://yeoby1224.github.io/korea-fishing-map/og-image.png">
<meta name="twitter:image" content="https://yeoby1224.github.io/korea-fishing-map/og-image.png">
```

다른 호스팅으로 옮길 때는 `https://yeoby1224.github.io/korea-fishing-map` 부분만 새 주소로 바꾸면 됩니다.

## 방문자의 기록

즐겨찾기·출조 날짜·조과·메모는 **방문자 각자의 브라우저 localStorage**에만 저장됩니다
(`fav:`, `visited:`, `visited_at:`, `note:`, `logs:` 접두어의 항목별 키). 서버로 보내지 않고,
처음 방문했을 때는 아무 기록도 없는 상태로 시작합니다. 방문자는 ‘내 기록’에서 `.json` 백업 파일로
내보내거나 다시 불러올 수 있습니다.

‘내 위치’는 브라우저 위치 권한을 허용했을 때만 쓰이며, 좌표를 저장하지 않습니다.
핀을 눌렀을 때 나오는 위치 미리보기는 페이지에 들어 있는 해안선을 잘라 그린 것이라 외부 지도에
접속하지 않습니다(‘구글 지도에서 열기’·‘카카오맵’은 눌렀을 때만 이동).

## 이 지도에 대하여

2026년 12월 14일까지 확인한 자료를 합친 **참고용** 지도입니다. 핀은 구역·어항의 대표점이고,
실제 경계는 고시에 붙은 위치도와 현장 안내판이 기준입니다. 지도에 없다고 낚시가 허용되는 것은 아닙니다.
주요 근거는 「낚시 관리 및 육성법」, 「어촌·어항법」 제45조 제9호(법률 제21571호), 「수산자원관리법」,
지자체 고시·공고, 해양수산부 전국어항 현황(2026.9.1) 등이며, 항목별 출처 링크는 핀을 눌러 볼 수 있습니다.
