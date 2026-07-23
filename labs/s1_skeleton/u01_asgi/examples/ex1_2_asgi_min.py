"""
[예제 1-2] 프레임워크 없는 최소 ASGI 앱

무엇을 보여주나
- ASGI 앱은 (scope, receive, send)를 받는 async callable이라는 것
- 응답이 http.response.start / http.response.body "이벤트의 나열"이라는 것
- send를 여러 번 나눠 부를 수 있다는 것 (스트리밍의 기반)
- 서버 기동/종료 시 lifespan 이벤트가 먼저 도착한다는 것

실행
    uv run uvicorn labs.s1_skeleton.u01_asgi.examples.ex1_2_asgi_min:app --port 8002
    curl "http://127.0.0.1:8002/hello?x=1"

예상 출력 (서버 콘솔)
    [scope] type=lifespan
    [scope] type=http method=GET path=/hello query=b'x=1'
"""
import asyncio


async def app(scope, receive, send):
    if scope["type"] == "lifespan":
        print("[scope] type=lifespan")
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                await send({"type": "lifespan.shutdown.complete"})
                return

    if scope["type"] == "http":
        print(f"[scope] type=http method={scope['method']} "
              f"path={scope['path']} query={scope['query_string']}")

        await send({
            "type": "http.response.start",
            "status": 200,
            "headers": [(b"content-type", b"text/plain; charset=utf-8")],
        })
        # 바디를 두 번에 나눠 전송 — WSGI에선 불가능한 형태
        await send({"type": "http.response.body",
                    "body": "첫 조각 / ".encode(),
                    "more_body": True})
        await asyncio.sleep(0.5)  # 이 대기 동안 루프는 다른 요청을 처리할 수 있다
        await send({"type": "http.response.body",
                    "body": "둘째 조각\n".encode(),
                    "more_body": False})