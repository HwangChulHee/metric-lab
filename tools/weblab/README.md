# weblab — uvicorn과 FastAPI의 최소 재현

개념을 문장이 아니라 **동작하는 코드**로 이해하기 위한 학습 도구. 장을 지나며 성장한다. 구현이 목적이 아니라 독해가 목적이므로, 코드는 기능보다 읽기 쉬움을 우선한다. 시각화 없음 — 터미널 print로 처리 흐름을 본다.

## 파일

- `mini_server.py` — uvicorn 역할: 소켓 → HTTP 파싱 → scope/receive/send 구성 → 앱 호출
- `mini_framework.py` — FastAPI 역할: ASGI callable이 되어 라우팅·변환 계층 제공
- `verify.py` — 자체 검증 + 진짜(uvicorn/FastAPI)와의 대조

## 실행

```bash
uv run python -m tools.weblab.verify          # mini 조합 자체 검증
uv run uvicorn tools.weblab.verify:app        # 같은 앱을 진짜 서버에 (호환 증명)
```

## 성장 이력

| 장 | 추가된 것 |
|---|---|
| u01/u1 | mini_server(HTTP 파싱, scope, receive/send, 앱 호출), mini_framework(라우팅 dict, 바디 조립, 응답 변환, lifespan 응답) |
| u01/u2 | (예정) mini_server에 lifespan 발신, keep-alive |
| s1/u03장 | (예정) Depends 해석기 |
| s2 | (예정) 미들웨어 체인 |
| s3 | (예정) 미니 이벤트 루프 |
