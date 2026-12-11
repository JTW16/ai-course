# 캡처일정

대화 캡처를 공유하면 젬마4가 날짜·시간·장소를 읽어 저장하고, 버튼 한 번으로 구글 캘린더 새 일정 화면을 채워 여는 모바일 웹(PWA). 기획은 [SPEC.md](SPEC.md), 진행 기록은 [PROGRESS.md](PROGRESS.md).

https://unscrew-darling-monsoon.ngrok-free.dev

## 1. 설치

Python 3.10 이상. `week15` 폴더에서:

```powershell
pip install -r requirements.txt
```

젬마 서버에 API 키가 필요하면 환경 변수로 넣는다 (필요 없으면 생략).

```powershell
$env:GEMMA_API_KEY = "키"
```

선택: `GEMMA_TIMEOUT` (초, 기본 180), `PORT` (기본 5000).

## 2. PC에서 실행

```powershell
python app/app.py
```

PC 브라우저로 http://127.0.0.1:5000 을 열면 목록 화면이 나온다. [사진 올리기]로 캡처를 고르면 저장 결과가 나온다.
DB는 처음 실행할 때 `app/schedule.db`로 만들어진다. 캡처 이미지는 저장하지 않는다.

## 3. 폰에서 쓰기 (ngrok 고정 주소)

PWA 설치와 공유받기는 HTTPS에서만 동작하고, 설치한 주소에 묶인다. 그래서 ngrok **무료 고정 도메인**을 쓴다.

1. https://dashboard.ngrok.com 에서 가입 → `authtoken` 등록 → **Domains**에서 무료 고정 도메인 하나 받기.
2. Flask를 켠 상태에서 다른 터미널에서:
   ```powershell
   ngrok http --url=내-고정-도메인.ngrok-free.app 5000
   ```
3. 안드로이드 폰 크롬으로 `https://내-고정-도메인.ngrok-free.app` 열기.
   ngrok 경고 화면이 나오면 [Visit Site]를 한 번 누른다.
4. 크롬 메뉴(⋮) → **홈 화면에 추가 → 설치**.
5. 대화 화면 캡처 → 캡처 툴바 [공유] → **캡처일정** 선택 → 결과 화면.
6. 일정 카드의 **[캘린더에 추가]** → 채워진 구글 캘린더 화면에서 [저장].

PC의 Flask와 ngrok이 둘 다 켜져 있어야 폰에서 쓸 수 있다. 꺼져 있으면 설치한 앱은 "서버에 연결할 수 없어요"를 보여 준다.

## 4. 테스트

`week15` 폴더에서:

```powershell
python -m unittest discover -s extract -t .
```

```powershell
python -m unittest discover -s app
```

젬마 서버를 부르지 않는 테스트다 (48개). 실제 서버로 캡처를 보내 보려면:

```powershell
python -m extract.try_server test_image.png
```

`test_image.png`는 `python extract/make_sample.py`로 만든 가짜 대화 캡처다 (실제 개인정보 없음).

## 5. 구조

```
week15/
├── extract/
│   ├── gemma_client.py   # 이미지 → JPEG 변환(큰 사진은 축소) → 젬마4 호출
│   ├── main.py           # 프롬프트(오늘 날짜·규칙)와 extract_schedules()
│   ├── parser.py         # JSON 꺼내기, 날짜·시간 형식 검사
│   ├── try_server.py     # 실제 서버 시험
│   └── make_sample.py    # 시험용 캡처 생성
└── app/
    ├── app.py            # Flask 경로, DB, 오류 안내
    ├── logic.py          # 정렬, D-day, 캘린더 링크
    ├── templates/        # 목록, 결과, 수정, 안내 화면
    └── static/           # manifest.json, service-worker.js, 아이콘, style.css
```

| 경로 | 하는 일 |
|---|---|
| `GET /` | 목록 (다가오는 순 → 날짜 없음 → 지난 일정 흐리게) + [사진 올리기] |
| `POST /upload` | 사진 올리기 (여러 장) |
| `POST /share` | 공유 메뉴로 받기 (Web Share Target). `/upload`와 같은 함수 사용 |
| `GET /result?ids=…` | 저장 결과 |
| `GET·POST /events/<id>/edit` | 수정 |
| `POST /events/<id>/delete` | 삭제 |
| `GET /service-worker.js`, `/manifest.json` | PWA |

## 6. 한계

- 안드로이드 크롬 전용 (아이폰 사파리는 공유받기를 지원하지 않음).
- 한 번에 사진 10장, 합계 50MB까지.
- 실습 젬마 서버가 붐비면 결과까지 1~2분 걸릴 수 있다.
