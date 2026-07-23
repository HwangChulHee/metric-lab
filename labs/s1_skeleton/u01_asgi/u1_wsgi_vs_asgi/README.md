# u1. 서버와 프레임워크는 서로를 어떻게 부르는가 — ASGI

## 질문

`uvicorn app.main:app` — 매일 치게 될 이 명령에서 uvicorn은 뭐고 app은 뭔가?
FastAPI는 서버인가? 아니라면, 실제로 소켓을 잡고 있는 건 누구이며
둘은 무슨 약속으로 대화하는가?

## 미니 구현체

이 유닛의 교재는 문장이 아니라 코드다. `tools/weblab/`에 두 파일이 있다:

- [`mini_server.py`](/tools/weblab/mini_server.py) — uvicorn의 역할을 재현. 소켓에서 바이트를 읽고, HTTP를 파싱하고, **앱을 호출한다**
- [`mini_framework.py`](/tools/weblab/mini_framework.py) — FastAPI의 역할을 재현. **앱이 되어**, 저수준 계약을 개발자 대신 상대한다

먼저 실행해서 돌아가는 걸 확인한다 (레포 루트에서):

```bash
uv run python -m tools.weblab.verify
```

터미널에 `[mini_server]`와 `[mini_framework]` 로그가 섞여 나온다.
**두 프로그램이 협업하고 있다는 뜻이다.** 이 유닛이 끝나면 저 로그의 모든 줄이
코드 어디서 나왔는지 알게 된다.

두 파일의 심장만 발췌하면 이렇다:

```python
# mini_server.py — 서버 쪽 심장
scope = {"type": "http", "method": method, "path": unquote(path),
         "query_string": query.encode(), "headers": headers, ...}

async def receive(): ...   # 서버가 만들어 주는 통로 1 (요청 바디가 나오는 곳)
async def send(message): ...  # 서버가 만들어 주는 통로 2 (응답 이벤트가 들어가는 곳)

await app(scope, receive, send)   # ★ 서버가 앱을 호출한다. ASGI의 전부.
```

```python
# mini_framework.py — 프레임워크 쪽 심장
class MiniAPI:
    async def __call__(self, scope, receive, send):   # ★ 그 호출을 받는 곳
        handler = self.routes.get((scope["method"], scope["path"]))  # 라우팅
        body = await self._read_body(receive)          # 이벤트 → 편한 값
        status, response_body = await handler(scope, body)  # 개발자 코드 실행
        await self._respond(send, status, response_body)    # 값 → 이벤트
```

## 줄 주해 — 개념이 코드 어느 줄인가

| 개념 | 코드 위치 |
|---|---|
| "서버가 앱을 호출한다" (ASGI의 본질) | mini_server 6번 단계: `await app(scope, receive, send)` |
| "FastAPI 앱도 결국 호출 가능한 객체" | mini_framework: `async def __call__(self, ...)` |
| "scope = 연결의 불변 메타데이터" | mini_server 4번 단계: dict 조립 |
| "요청 바디는 이벤트로 온다" | mini_server의 `receive()` / mini_framework의 `_read_body()` |
| "응답도 이벤트 2종의 나열" | mini_framework의 `_respond()` → mini_server의 `send()` |
| "이벤트를 진짜 HTTP 바이트로 바꾸는 건 서버" | mini_server의 `send()` 내부 `writer.write(...)` |
| "라우팅 = scope를 보고 함수 고르기" | mini_framework `__call__`의 `self.routes.get(...)` |
| "lifespan = 기동/종료도 같은 규약의 이벤트" | mini_framework의 `_handle_lifespan()` |

## 자세한 설명

### 1. 왜 두 프로그램으로 나뉘어 있나

웹 서비스에는 성격이 다른 두 종류의 일이 있다.

**배관 작업**: 소켓 열기, 연결 수락, HTTP 바이트 파싱, 타임아웃, keep-alive.
mini_server의 1~3번 단계가 이것이다. 어떤 서비스를 만들든 토씨 하나 안 바뀌는 일.

**비즈니스 로직**: "이 요청에 뭐라고 답할까". verify.py의 `hello`, `echo` 함수가
이것이다. 서비스마다 완전히 다른 일.

이 둘을 한 몸으로 만들면 프레임워크마다 서버를 새로 짜야 한다. 그래서 파이썬
진영은 둘 사이를 **표준 호출 규약**으로 잘랐다. mini_server를 다시 보면, 이
서버는 hello나 echo의 존재를 전혀 모른다. 아는 것은 단 하나 —
`app(scope, receive, send)`라는 시그니처로 호출하면 된다는 약속뿐이다.
그 약속의 이름이 ASGI다 (동기 시절의 약속은 WSGI).

약속의 힘은 **조합 자유**다. verify.py에서 확인했듯 MiniAPI는 mini_server
위에서도 돌고, 진짜 uvicorn 위에서도 돈다. 반대로 mini_server는 (기능이 닿는
범위에서) 어떤 ASGI 앱이든 돌릴 수 있다. 서버와 프레임워크가 서로의 내부를
모른 채 표준 시그니처 하나로 맞물린다.

그래서 첫 질문의 답: **FastAPI는 서버가 아니다.** FastAPI는 "ASGI callable을
만들어 주는 도구"이고, 소켓을 잡는 건 uvicorn이다. `uvicorn app.main:app`은
"uvicorn(서버)아, 이 app(ASGI callable)을 서빙해라"라는 명령이다. weblab으로
번역하면 `mini_server.run(app)` 그 자체다.

### 2. 계약의 3요소 — scope, receive, send

서버가 앱을 부를 때 건네는 세 인자가 계약의 전부다. mini_server가 각각을
어떻게 만드는지 따라가 보자.

**scope** — 연결 하나의 수명 동안 변하지 않는 정보만 담은 평범한 dict.
mini_server 4번 단계에서 파싱 결과를 조립한 그것이다.

| 키 | mini_server에서의 출처 | 주의점 |
|---|---|---|
| `"type"` | 서버가 결정 (`"http"`) | lifespan/websocket도 여기로 구분 |
| `"method"`, `"path"` | 요청 라인 파싱 | path는 unquote된 str |
| `"query_string"` | 요청 라인의 `?` 뒤 | **bytes**. 파싱 안 됨 |
| `"headers"` | 헤더 줄들 | **(소문자 bytes, bytes) 쌍 리스트** |
| `"client"` | 소켓 정보 | (host, port) |

query와 헤더가 str이 아니라 bytes인 건 설계다 — 디코딩에도 비용이 들므로,
할지 말지를 서버가 아니라 프레임워크가 정하게 미룬 것이다. FastAPI가 주는
`request.query_params` 같은 편의물은 전부 이 bytes를 나중에 가공한 결과물이다.

**바디가 scope에 없다**는 점이 중요하다. 바디는 크기를 미리 알 수 없고
(10GB 업로드일 수 있다), 천천히 도착할 수 있다. 그래서 "불변 메타데이터"인
scope에 못 들어가고, 아래의 이벤트 통로로 흘러온다.

**receive** — 서버가 만들어 앱에게 쥐여 주는 함수. 앱이 부르면 요청 쪽
사건이 dict 이벤트로 나온다:

```python
{"type": "http.request", "body": b"...청크...", "more_body": True}   # 더 있음
{"type": "http.request", "body": b"...마지막...", "more_body": False} # 끝
{"type": "http.disconnect"}                                          # 클라이언트 이탈
```

mini_framework의 `_read_body()`가 이 이벤트들을 `more_body`가 False일 때까지
모아서 bytes 하나로 합친다. 핸들러 함수가 이벤트 스트림의 존재조차 모르는 건
프레임워크가 이 지루한 일을 대신해 주기 때문이다 — **프레임워크의 존재
이유가 바로 이런 변환 계층이다.**

**send** — 역방향 통로. 앱이 응답을 "이벤트의 나열"로 보낸다:

```python
{"type": "http.response.start", "status": 200, "headers": [...]}  # 정확히 1회, 먼저
{"type": "http.response.body", "body": b"...", "more_body": True} # 여러 번 가능
```

mini_framework `_respond()`가 (status, bytes)를 이 두 이벤트로 변환하고,
mini_server의 `send()`가 이벤트를 받아 `HTTP/1.1 200 ...` 같은 **진짜 HTTP
바이트로 직렬화**해 소켓에 쓴다. 역할 분담을 보라 — 앱은 HTTP 문법을 모르고
(이벤트만 안다), 서버는 응답 내용을 모른다 (직렬화만 한다).

start가 body보다 먼저여야 하는 규칙은 HTTP 자체의 순서(헤더가 바디보다 먼저
전송됨)를 이벤트 순서로 옮긴 것이다. 어기면 어떻게 되는지는 유제 4에서 직접
부숴 본다.

### 3. 왜 "함수 호출-리턴"이 아니라 "이벤트 스트림"인가 — WSGI의 한계

옛 규약 WSGI는 훨씬 단순했다:

```python
def app(environ, start_response):        # environ: 요청 정보 dict
    start_response("200 OK", [...])      # 헤더 확정
    return [b"hello"]                    # 바디 리턴 → 끝
```

"함수 호출 1회 = 요청-응답 1회". 명쾌하지만, 이 형태 자체가 세 가지를
원천 봉쇄한다.

**한계 1 — 대기 중 다른 일을 못 한다.** `app()`은 평범한 동기 함수라서 안에서
DB를 0.5초 기다리면 그 스레드가 0.5초 통째로 멈춘다. 그래서 WSGI 세계의
동시성은 "요청당 스레드/프로세스 1개"이고, 동시 접속 1만이면 스레드 1만 개가
필요하다. 스레드는 개당 수 MB 스택과 전환 비용을 먹는다.

**한계 2 — 리턴 후에 더 보낼 수 없다.** 함수가 리턴하는 순간 이 요청의 생은
끝이다. 응답을 조금씩 이어 보내는 통로가 계약에 없다.

**한계 3 — 서버→앱 방향의 후속 사건이 없다.** 클라이언트가 끊었는지, 추가
메시지를 보냈는지 앱이 알 길이 없다. WebSocket이 WSGI에 못 올라가는 이유다.

ASGI의 세 가지 변화가 이 한계들과 1:1로 대응한다:

| 변화 | 부수는 한계 |
|---|---|
| 함수가 `async`가 됐다 → await 지점에서 제어권을 반납, 그동안 같은 프로세스가 다른 요청 처리 | 한계 1 |
| 응답이 리턴값이 아니라 `send` 이벤트의 나열 → `more_body=True`로 계속 보냄 | 한계 2 |
| `receive` 통로 → disconnect, 추가 메시지가 이벤트로 도착 | 한계 3 |

한 문장으로: **통신 모델을 "값 하나 받고 값 하나 리턴"에서 "양방향 이벤트
스트림"으로 일반화한 것이 ASGI다.** 그 대가로 미니 구현에서 봤듯 코드가
길어졌다 — 단순함을 내주고 표현력을 얻은 거래다.

주의: "async라서 빠르다"가 아니다. 정확한 문장은 "**핸들러가 기다림을 await로
표현하면, 그 대기 시간에 같은 프로세스가 다른 요청을 진행할 수 있다**"이다.
await 없이 기다리면(`time.sleep`, 동기 DB 드라이버) 이점은 0이 되고 오히려
전체가 멈춘다. 이 참사의 재현·실측은 u10(이벤트 루프)의 메인 이벤트다.

### 4. lifespan — 기동과 종료도 같은 규약으로

통신이 이벤트로 일반화되자, HTTP가 아닌 것도 같은 규약에 올라탄다.
`scope["type"]`이 그 구분자다: `"http"`, `"websocket"`, 그리고 `"lifespan"`.

lifespan은 "서버가 켜졌다/꺼진다"는, 연결도 아닌 사건을 가상의 연결처럼
취급한 것이다. 서버가 기동하면서 앱을 lifespan scope로 한 번 호출하면, 앱은
`lifespan.startup` 이벤트를 받고 준비 작업(나중엔 DB 풀 생성이 여기 들어간다)
후 complete로 응답한다. mini_framework의 `_handle_lifespan()`이 이 대화의
앱 쪽이다. 검증 2에서 uvicorn 로그에 `[mini_framework] lifespan: startup 수신`이
찍힌 것이 서버 쪽 증거다 (mini_server는 아직 lifespan을 안 보낸다 — u2에서 추가).

## 진짜와 대조

미니 구현은 이해용이고, 주장은 진짜로 검증한다.

```bash
# 대조 1: 우리 프레임워크를 진짜 서버에
uv run uvicorn tools.weblab.verify:app
curl -X POST http://127.0.0.1:8000/echo -d hello     # → hello
# → MiniAPI가 ASGI 규약을 지켰다는 증명. 로그에서 lifespan 수신도 확인할 것

# 대조 2: 진짜 프레임워크의 정체 확인 (FastAPI 설치 후)
uv run python -c "
from fastapi import FastAPI
app = FastAPI()
print(callable(app))                  # True — 결국 호출 가능한 객체
print(type(app).__call__)             # __call__이 있다. MiniAPI와 같은 구조
"
```

## [기초 보충]

**`__call__` 던더 메서드** — `obj(...)` 문법은 `type(obj).__call__(obj, ...)`
호출로 번역된다. MiniAPI 인스턴스가 함수처럼 불릴 수 있는 이유. 서버 입장에선
앱이 함수인지 `__call__` 가진 객체인지 구분할 필요가 없다.
→ 제대로는 python-lab 15장(속성 탐색)에서.

**`async def` / `await` (u1에 필요한 최소치)** — `async def` 함수는 호출해도
바로 실행되지 않고 코루틴 객체를 만들며, `await`가 "여기서 기다릴 수 있음"을
표시한다. 지금은 "await 지점에서 다른 작업이 끼어들 수 있다" 정도만 갖고
가면 되고, 전체 그림은 u10에서 미니 이벤트 루프로 연다.

**`nonlocal`** — mini_server의 `receive()`가 바깥 함수의 `body_delivered`를
수정하기 위해 사용. 중첩 함수에서 한 겹 바깥의 지역 변수에 재할당하려면 필요.
→ python-lab 7장(클로저)에서.

## metric-lab에서 이 유닛의 위치

우리가 만들 수집 서버는 다수 디바이스의 동시 유입을 받는다 — 3절의 "대기
중 다른 요청 처리"가 그 전제다. 나중에 SSE 스트리밍(s6)을 하는데, `more_body=True`로
body 이벤트를 계속 보내는 구조가 그 기반이다. 그리고 앞으로 배울 FastAPI
기능들은 전부 오늘 본 3요소의 가공이다: 라우팅은 scope 매칭(오늘 dict 버전으로
만들었다), Request 객체는 scope+receive의 포장, 미들웨어는 앱을 감싸는 또 다른
ASGI callable(s2에서 weblab에 직접 추가한다).

## 예제 · 유제

- `examples.py` — WSGI와 ASGI를 나란히 실행하며 계약의 차이를 눈으로 관찰
- `exercises.py` — 개념 문답 + 핸들러 작성 + 규약 파괴 실험

## 요약 (직접 작성, 2~3문장)

<!-- 유제까지 끝낸 뒤, 면접에서 답한다고 생각하고 -->

1.
2.
3.
