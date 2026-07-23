"""
[유제 1-1 · 변형형] raw ASGI 에코 서버

목표: 프레임워크 없이, POST 바디를 그대로 되돌려주는 ASGI 앱을 완성한다.
README 1절과 examples/ex1_2만 봤으면 풀 수 있다.

실행 (완성 후)
    uv run uvicorn labs.s1_skeleton.u01_asgi.exercises.ex1_1_asgi_echo:app --port 8003
    curl -X POST http://127.0.0.1:8003/echo -d "hello metric-lab"
    → hello metric-lab

--- 개념 문답 (주석으로 답변) ---

Q1. ex1_2에서 lifespan 처리를 지우고 uvicorn으로 실행하면 어떻게 될지
    예측하고, 실제로 지워서 실행한 결과와 비교하라.
# A1:
#

Q2. WSGI에서는 요청 바디를 environ["wsgi.input"].read()로 한 번에 읽는다.
    ASGI는 왜 receive()를 "반복 호출"하는 구조로 설계됐을까?
    (힌트: 10GB 파일 업로드를 받는 서버를 상상해볼 것)
# A2:
#

Q3. 아래 TODO-2에서 more_body를 확인하지 않고 첫 receive() 결과만 쓰면,
    어떤 요청에서 버그가 되는가?
# A3:
#
"""


async def read_body(receive) -> bytes:
    """요청 바디 전체를 모아서 반환한다."""
    body = b""
    more_body = True
    while more_body:
        message = await receive()
        # TODO-2: message에서 바디 청크를 꺼내 body에 누적하고,
        #         more_body 값을 갱신하라.
        #         (이벤트 형태는 {"type": "http.request", "body": bytes, "more_body": bool})
        ...
    return body


async def app(scope, receive, send):
    # lifespan 처리 (제공)
    if scope["type"] == "lifespan":
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                await send({"type": "lifespan.shutdown.complete"})
                return

    if scope["type"] == "http":
        # TODO-1: POST /echo 가 아니면 404를 응답하고 리턴하라.
        #         (scope의 어떤 키를 봐야 하는지는 ex1_2 콘솔 출력 참고.
        #          404 응답도 start/body 두 이벤트면 된다. 바디는 b"not found")
        ...

        body = await read_body(receive)

        # TODO-3: 받은 body를 그대로 돌려주는 200 응답을 보내라.
        #         content-type은 요청을 따라가지 말고 text/plain으로 고정.
        ...