"""u1 예제: WSGI와 ASGI를 나란히 실행해 계약의 차이를 관찰한다.

실행 (레포 루트에서):
    uv run python labs/s1_skeleton/u01_asgi/u1_wsgi_vs_asgi/examples.py wsgi
    uv run python labs/s1_skeleton/u01_asgi/u1_wsgi_vs_asgi/examples.py asgi

관찰 순서:
  1) wsgi 모드로 띄우고:  curl "http://127.0.0.1:8801/hello?x=1"
     → 서버 콘솔의 environ 출력 확인. 값들이 이미 str로 디코딩돼 있음
  2) asgi 모드로 띄우고:  curl "http://127.0.0.1:8900/hello?x=1"
     → scope 출력 확인. query_string과 headers가 bytes임
  3) asgi 모드에서 터미널 2개로 동시에:
     curl "http://127.0.0.1:8900/slow" & curl "http://127.0.0.1:8900/hello?x=1"
     → slow가 2초 기다리는 "동안" hello가 먼저 응답되는지 관찰
        (await 지점에서 제어권이 반납된다는 것의 실물)
"""
import sys
from pathlib import Path

# 레포 루트를 import 경로에 추가 (tools.weblab을 쓰기 위함)
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))


# ═══════════════════════════════════════════════════════════
# 예제 1. WSGI — 함수 호출 1회 = 요청 1회
# ═══════════════════════════════════════════════════════════
def run_wsgi():
    from wsgiref.simple_server import make_server

    def wsgi_app(environ, start_response):
        print("── environ (일부) ──")
        for key in ("REQUEST_METHOD", "PATH_INFO", "QUERY_STRING"):
            value = environ.get(key)
            print(f"  {key:15s}= {value!r}  ({type(value).__name__})")

        start_response("200 OK", [("Content-Type", "text/plain; charset=utf-8")])
        return ["WSGI 응답\n".encode()]
        # 리턴하면 끝. 이 뒤에 데이터를 더 보낼 통로가 계약에 없다.

    with make_server("127.0.0.1", 8801, wsgi_app) as server:
        print("WSGI 서버: http://127.0.0.1:8801")
        server.serve_forever()


# ═══════════════════════════════════════════════════════════
# 예제 2. ASGI — 프레임워크 없이 raw로 작성한 앱을 weblab 서버에
# ═══════════════════════════════════════════════════════════
def run_asgi():
    import asyncio
    from tools.weblab.mini_server import run

    async def raw_asgi_app(scope, receive, send):
        if scope["type"] != "http":
            return

        print("── scope (일부) ──")
        for key in ("method", "path", "query_string", "headers"):
            value = scope[key]
            print(f"  {key:13s}= {value!r}  ({type(value).__name__})")

        await send({"type": "http.response.start", "status": 200,
                    "headers": [(b"content-type", b"text/plain; charset=utf-8")]})

        if scope["path"] == "/slow":
            # 응답을 두 번에 나눠 보내며 사이에 2초 대기.
            # 이 대기는 await이므로 그동안 다른 요청이 처리될 수 있다.
            await send({"type": "http.response.body",
                        "body": "slow: 첫 조각... ".encode(), "more_body": True})
            await asyncio.sleep(2)
            await send({"type": "http.response.body",
                        "body": "둘째 조각 (2초 뒤)\n".encode(), "more_body": False})
        else:
            await send({"type": "http.response.body",
                        "body": "ASGI 응답\n".encode(), "more_body": False})

    run(raw_asgi_app)  # 포트 8900


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "asgi"
    run_wsgi() if mode == "wsgi" else run_asgi()
