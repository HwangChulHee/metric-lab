"""
[예제 1-1] 프레임워크 없는 최소 WSGI 앱

무엇을 보여주나
- WSGI가 함수 시그니처 약속일 뿐이라는 것
- environ dict에 요청 정보가 통째로 들어온다는 것
- 함수가 리턴하는 순간 응답이 종료된다는 것 (스트리밍 불가의 이유)

실행
    uv run labs/s1_skeleton/u01_asgi/examples/ex1_1_wsgi_min.py
    curl "http://127.0.0.1:8001/hello?x=1"

예상 출력 (서버 콘솔)
    -- environ 일부 --
    REQUEST_METHOD = GET
    PATH_INFO      = /hello
    QUERY_STRING   = x=1
    ...
"""
from wsgiref.simple_server import make_server


def app(environ, start_response):
    print("-- environ 일부 --")
    for key in ("REQUEST_METHOD", "PATH_INFO", "QUERY_STRING", "HTTP_USER_AGENT"):
        print(f"{key:15s}= {environ.get(key)}")

    start_response("200 OK", [("Content-Type", "text/plain; charset=utf-8")])
    # 리턴하면 이 요청은 여기서 끝. 이후에 데이터를 더 보낼 방법이 없다.
    return ["WSGI 응답\n".encode()]


if __name__ == "__main__":
    with make_server("127.0.0.1", 8001, app) as server:
        print("WSGI 서버: http://127.0.0.1:8001 (Ctrl+C 종료)")
        server.serve_forever()