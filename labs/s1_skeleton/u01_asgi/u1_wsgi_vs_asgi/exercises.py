"""u1 유제

풀이 방법:
- 유제 1: docstring 안에 답을 문장으로 작성
- 유제 2: 예측을 먼저 주석으로 쓰고 → 실행 → 관찰 결과를 주석으로 추가
- 유제 3: TODO 채워서 구현 → 실행해 확인
- 유제 4: 예측 먼저 → 실행 → 관찰과 이유를 주석으로

실행 (레포 루트에서):
    uv run python labs/s1_skeleton/u01_asgi/u1_wsgi_vs_asgi/exercises.py ex3
    uv run python labs/s1_skeleton/u01_asgi/u1_wsgi_vs_asgi/exercises.py ex4
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from tools.weblab.mini_framework import MiniAPI
from tools.weblab.mini_server import run


# ═══════════════════════════════════════════════════════════
# 유제 1. 틀린 부분 고치기 (개념)
# ═══════════════════════════════════════════════════════════
"""
문제:
  "FastAPI는 고성능 웹 서버라서 소켓에서 직접 요청을 읽는다.
   uvicorn은 FastAPI에 내장된 실행 플러그인이다."

틀린 부분 (몇 개인지, 각각 왜 틀렸는지):
  → FastAPI는 웹서버가 아니라 코드작성을 도와주는 프레임워크다.
  uvicorn은 FastAPI와 무관한 파이썬 웹서버다.

고쳐 쓴 정확한 문장 (uvicorn app.main:app 이 무슨 뜻인지 포함):
  →FastAPI는 웹서버가 아니라 코드작성을 도와주는 프레임워크다.
  uvicorn은 FastAPI와 무관한 파이썬 웹서버다.
  uvicorn app.main:app은 uvicorn에 작성된 애플리케이션, app을 이식하는 명령어다.
"""


# ═══════════════════════════════════════════════════════════
# 유제 2. bytes의 이유 (개념 + 관찰)
# ═══════════════════════════════════════════════════════════
"""
examples.py의 wsgi/asgi 모드를 각각 실행해 environ과 scope 출력을 비교했을 때,

관찰: WSGI의 QUERY_STRING 타입은 (  str    ), ASGI의 query_string 타입은 ( byte    )

질문: ASGI는 왜 str로 디코딩해 주지 않고 bytes를 그대로 주는 설계를 택했나?
      "누가 그 비용을 낼지"의 관점에서 설명하라.
  → ASGI의 규약을 지킨 app이 알아서 파싱하도록. 자유로운 설계가 가능해진다.

질문: 그렇다면 FastAPI에서 우리가 쓰는 request.query_params 같은 str 값은
      누가, 언제 만든 것인가?
  → FastAPI가 server로부터 응답을 받아서 파싱한 결과이다.
"""


# ═══════════════════════════════════════════════════════════
# 유제 3. 핸들러 작성 (변형)
# ═══════════════════════════════════════════════════════════
# 목표: MiniAPI 위에 핸들러 두 개를 등록해 mini_server로 서빙한다.
# 핸들러 계약: async def handler(scope, body) -> (status, response_body_bytes)
#
# 확인 (완성 후):
#   uv run python .../exercises.py ex3
#   curl "http://127.0.0.1:8900/upper?text=hello"   → HELLO
#   curl -X POST http://127.0.0.1:8900/count -d "a b c"  → 3
#   curl http://127.0.0.1:8900/none                 → not found (404)

ex3_app = MiniAPI()


async def upper(scope, body):
    query = scope["query_string"].decode()      # b'text=hello' → 'text=hello'
    _, _, text = query.partition("=")           # ('text', '=', 'hello')
    response_body = (text.upper() + "\n").encode()
    return 200, response_body


async def count(scope, body):
    words = body.split()                        # b'a b c' → [b'a', b'b', b'c']
    response_body = (str(len(words)) + "\n").encode()
    return 200, response_body


# TODO: 두 핸들러를 ex3_app에 등록하라 (메서드/경로는 위 curl 예시에 맞게)
ex3_app.add_route("GET", "/upper", upper)
ex3_app.add_route("POST", "/count", count)

# ═══════════════════════════════════════════════════════════
# 유제 4. 규약 부수기 (파괴)
# ═══════════════════════════════════════════════════════════
# 아래 앱은 http.response.start보다 body를 먼저 보낸다.
"""
예측 (실행 전에 작성):
  Q1. mini_server로 서빙하고 curl을 보내면 클라이언트에는 뭐가 도착할까?
      (힌트: mini_server의 send()는 이벤트 순서를 검사하지 않는다.
       start 없이 body가 오면 어떤 "바이트"가 소켓에 먼저 쓰일지 생각해 볼 것)
  → 예측: content_length가 없어서 이상이 생기지 않을까... content_length를 통해서 받을 body의 크기를 알아야되는데 그게 안되니까

  Q2. 같은 앱을 진짜 uvicorn으로 서빙하면? (관대할까, 엄격할까?)
      uv run uvicorn labs.s1_skeleton.u01_asgi.u1_wsgi_vs_asgi.exercises:broken_app
  → 예측: 안되지 않을까.

실행 후:
  관찰 (mini_server): 가동됨
  관찰 (uvicorn): Internal server Error
  이 차이에서 알 수 있는 것 — "규약"과 "구현"의 관계는?
  → 규약은 말그대로 서버와 호환되는 규칙이고 구현에 따라 에러가 날수도 나지않을수도 있는거지.
"""


async def broken_app(scope, receive, send):
    if scope["type"] == "lifespan":
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                await send({"type": "lifespan.shutdown.complete"})
                return
    if scope["type"] != "http":
        return
    # 순서 위반: start 없이 body부터
    await send({"type": "http.response.body", "body": b"body first!?\n"})
    await send({"type": "http.response.start", "status": 200, "headers": []})


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "ex3"
    run(ex3_app) if which == "ex3" else run(broken_app)
