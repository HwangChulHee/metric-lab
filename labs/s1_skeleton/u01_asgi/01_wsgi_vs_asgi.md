# u01-1. WSGI vs ASGI — 프로토콜의 실체

### 1.1 왜 "프로토콜"이 필요한가

웹 서비스는 사실 두 개의 프로그램이 협업하는 구조다.

```
브라우저 ──HTTP──> [서버]  ──???──> [애플리케이션]
                  uvicorn           FastAPI로 만든 우리 코드
                  gunicorn          Django로 만든 코드
```

- **서버**의 일: 소켓 열기, 연결 수락, HTTP 바이트 파싱, 타임아웃, keep-alive 관리. 어떤 서비스든 똑같이 필요한 배관 작업
- **애플리케이션**의 일: "이 요청에 뭐라고 응답할까"라는 비즈니스 로직

이 둘을 한 몸으로 만들면 프레임워크마다 서버를 새로 짜야 한다. 그래서 파이썬 진영은 둘 사이의 **호출 규약**을 표준으로 박았다. "서버는 애플리케이션을 이런 시그니처로 호출하고, 애플리케이션은 이런 형태로 응답한다"는 약속. 그게 WSGI(2003, PEP 333 → PEP 3333)이고, 그 비동기 후계자가 ASGI다.

이 약속의 힘은 조합 자유다. gunicorn은 Django도 Flask도 돌리고, uvicorn은 FastAPI도 Starlette도 raw ASGI 함수도 돌린다. 서버는 프레임워크를 모르고, 프레임워크는 서버를 모른다. 표준 시그니처만 서로 알 뿐이다.

중요한 관점 전환 하나: **FastAPI는 서버가 아니다.** FastAPI는 "ASGI 규약을 따르는 callable을 만들어주는 도구"이고, 실제로 소켓을 잡고 있는 건 uvicorn이다. `uvicorn app.main:app`이라는 명령이 정확히 그 관계다 — uvicorn(서버)에게 app(ASGI callable)을 건네주는 것.

### 1.2 WSGI 해부

```python
def app(environ, start_response):
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [b"hello"]
```

서버는 요청이 올 때마다 이 함수를 호출한다. 계약의 각 부분:

**environ** — 요청 전체가 담긴 평범한 dict. CGI 시절 환경변수 이름을 물려받았다.

| 키 | 내용 |
|---|---|
| `REQUEST_METHOD` | `"GET"`, `"POST"` ... |
| `PATH_INFO` | `"/hello"` |
| `QUERY_STRING` | `"x=1&y=2"` (파싱 안 된 원문) |
| `HTTP_*` | 요청 헤더들 (`HTTP_USER_AGENT` 등) |
| `wsgi.input` | 요청 바디를 읽을 수 있는 파일류 객체 |

프레임워크가 주는 `request.args` 같은 편의물은 전부 이 dict를 파싱한 결과물이다.

**start_response** — 상태줄과 헤더를 먼저 서버에 등록하는 콜백. "바디를 리턴하기 전에 헤더부터 확정하라"는 HTTP의 순서(헤더가 바디보다 먼저 전송돼야 함)를 함수 호출 순서로 강제한 설계다.

**반환값** — 바디 조각들의 iterable. 서버가 이걸 순회하며 소켓에 쓴다.

**WSGI의 구조적 한계** — 이 계약을 자세히 보면 세 가지가 원천적으로 불가능하다:

1. **핸들러 안에서의 동시성**: `app()`은 평범한 동기 함수다. 안에서 DB를 0.5초 기다리면 그 스레드는 0.5초 동안 완전히 멈춘다. 그래서 WSGI 서버의 동시성 모델은 "요청당 스레드/프로세스 하나" — gunicorn이 워커를 여러 개 띄우는 이유다. 동시 접속 1만 개면 스레드 1만 개가 필요한데, 스레드는 각각 메모리(기본 수 MB 스택)와 컨텍스트 스위칭 비용을 먹는다. 이게 C10K 문제다.
2. **응답 이후의 전송**: 함수가 리턴하면 이 요청의 생은 끝이다. 리턴 후에 데이터를 더 보낼 통로가 계약에 없다.
3. **서버 → 앱 방향의 후속 이벤트**: 클라이언트가 연결을 끊었는지, 추가 메시지를 보냈는지 앱이 알 방법이 없다. WebSocket이 WSGI 위에 못 올라가는 이유다.

즉 WSGI의 한계는 구현 품질 문제가 아니라 **"함수 호출 1회 = 요청 1개"라는 계약 형태 자체의 한계**다. 계약을 바꿔야 해결된다.

### 1.3 ASGI 해부 — 계약을 어떻게 바꿨나

```python
async def app(scope, receive, send):
    ...
```

세 가지 변화가 각각 WSGI의 한계 하나씩을 부순다.

**변화 1: 함수가 async가 됐다** → 한계 1 해결의 절반. 핸들러가 `await`하는 순간 제어권이 이벤트 루프로 반납되고, 루프는 그 시간에 다른 연결을 처리한다. 스레드 1만 개 대신 태스크 1만 개 — 태스크는 KB 단위라 한 프로세스가 수만 연결을 감당한다. (나머지 절반인 "이벤트 루프가 실제로 어떻게 굴리는가"는 u10에서.)

**변화 2: 요청/응답이 dict 인자가 아니라 이벤트 채널 2개(receive, send)가 됐다** → 한계 2, 3 해결. 통신이 "값 하나 받고 값 하나 리턴"에서 **양방향 이벤트 스트림**으로 일반화됐다. 응답은 이벤트를 여러 번 send하는 것이고, 클라이언트 측 사건은 receive로 도착한다.

**변화 3: 연결 메타데이터가 scope로 분리됐다** — scope는 "연결 하나의 수명 동안 불변인 정보"만 담는다.

| scope 키 (type="http") | 내용 |
|---|---|
| `"type"` | `"http"` / `"websocket"` / `"lifespan"` |
| `"method"`, `"path"` | `"POST"`, `"/ingest"` |
| `"query_string"`, `"headers"` | **bytes**다 (str 아님 — 디코딩 비용을 프레임워크 선택에 맡김) |
| `"client"`, `"server"` | (host, port) 튜플 |

바디가 scope에 없다는 점이 핵심 설계다. 바디는 크기를 알 수 없고(10GB 업로드일 수도), 천천히 도착할 수도 있으므로 이벤트로 나눠 받는다:

```python
# receive()가 돌려주는 이벤트
{"type": "http.request", "body": b"...청크...", "more_body": True}   # 더 온다
{"type": "http.request", "body": b"...마지막...", "more_body": False} # 끝
{"type": "http.disconnect"}                                          # 클라이언트가 끊음

# send()로 보내는 이벤트
{"type": "http.response.start", "status": 200, "headers": [...]}     # 딱 1회, 먼저
{"type": "http.response.body", "body": b"...", "more_body": True}    # 여러 번 가능
```

`http.response.start`를 1회만, body보다 먼저 — WSGI가 start_response 콜백으로 강제하던 순서를 ASGI는 이벤트 순서 규칙으로 강제한다. 같은 문제, 다른 표현.

**scope["type"]이 셋인 이유** — 계약이 이벤트 스트림으로 일반화되자, HTTP가 아닌 것도 같은 규약에 올라간다:
- `"http"`: 위에서 본 것
- `"websocket"`: connect/receive/send/disconnect가 전부 이벤트로 표현됨
- `"lifespan"`: 서버 기동/종료라는 **연결 없는 사건**조차 가상의 연결로 취급해 startup/shutdown 이벤트를 보낸다. FastAPI의 lifespan(DB 풀 생성/해제 등)이 여기 물린다. 예제 1-2에서 http보다 lifespan scope가 먼저 찍히는 게 이것이다.

### 1.4 동시성이 "생기는 지점"을 정확히 짚기

흔한 오해: "async를 쓰면 빨라진다." 정확한 문장은 이렇다 — **핸들러가 await로 기다리는 동안, 같은 프로세스가 다른 요청을 진행할 수 있게 된다.**

시나리오로 보면:

```
[WSGI, 워커 스레드 1개 가정]
요청A 도착 → DB 조회 0.5초 (스레드 정지) → 응답A → 그제야 요청B 시작
요청 10개 = 5초

[ASGI, 프로세스 1개]
요청A 도착 → await db.fetch() 에서 제어권 반납
  → 루프가 요청B 진행 → B도 await에서 반납 → C, D, ...
  → DB 응답 도착한 순서대로 재개
요청 10개 ≈ 0.5초 + α
```

단, 조건이 있다. **핸들러가 기다림을 await로 표현했을 때만** 반납이 일어난다. `time.sleep(0.5)`나 동기 DB 드라이버처럼 await 없이 기다리면 루프 전체가 인질로 잡히고, ASGI의 이점은 0이 된다 (이 참사의 재현과 측정이 u10의 메인 이벤트). metric-lab이 asyncpg 계열/async 전면 채택을 못 박은 이유가 이것이다.

### 1.5 metric-lab에서 이 유닛의 위치

- 수집 서버는 다수 디바이스의 **동시 유입**을 받는다 → 1.4의 모델이 전제
- 나중에 SSE 스트리밍(u22)을 한다 → `more_body: True`로 body 이벤트를 계속 보내는 구조가 그 기반
- 앞으로 만날 FastAPI 기능들의 정체가 전부 이 3개 인자의 가공이다: 라우팅=scope["path"] 매칭, Request 객체=scope+receive 포장, 미들웨어(u07)=app을 감싸서 scope/이벤트를 중간에서 조작하는 ASGI callable

### 관찰 포인트 (예제에서 확인)

- `ex1_1_wsgi_min.py`: environ의 실물, 리턴 즉시 응답이 끝나는 것
- `ex1_2_asgi_min.py`: scope의 실물(bytes인 값들 주목), send 2회 분할 전송, lifespan이 http보다 먼저 오는 것, sleep 0.5초 사이에 다른 curl 요청이 처리되는지 직접 확인해볼 것 (터미널 2개로)

### 유제

- `exercises/ex1_1_asgi_echo.py` — 변형: raw ASGI 에코 서버 + 개념 문답 3개

---


## 요약 (직접 작성, 2~3문장)

1.
2.
3.