# u01장. ASGI와 요청 생명주기 [핵심]

FastAPI가 올라타는 바닥을 이해한다. HTTP 요청 하나가 소켓에서 핸들러까지 도달하는 경로를, 미니 구현체(tools/weblab)를 키워 가며 본다.

## 유닛

| # | 유닛 | weblab 성장 | 요약 |
|---|---|---|---|
| u1 | [서버와 프레임워크는 서로를 어떻게 부르는가 — ASGI](u1_wsgi_vs_asgi/) | mini_server·mini_framework 탄생 | ☐ |
| u2 | uvicorn의 요청 처리 경로 | lifespan, keep-alive 추가 | |
| u3 | 핸들러 디스패치 — async와 sync의 갈림길 | | |

- 유닛 폴더는 시작 시점에 생성. 폴더가 없으면 아직 안 한 것
- 유닛이 닫히는 조건: exercises.py 답변 완료(리뷰 통과) + README 요약 직접 작성
