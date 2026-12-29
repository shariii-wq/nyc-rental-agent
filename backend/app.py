import urllib.error
from pathlib import Path
from pydantic import ValidationError
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles
from . import planner, tools

def answer(question, previous):
    try:
        raw = planner.make_plan(question, previous)
        plan = tools.Plan.model_validate(raw)
        if plan.action != "analyze":
            return {"status": plan.action, "message": plan.message, "plan": plan.model_dump()}
        return {"status": "ok", "plan": plan.model_dump(), "result": tools.run(plan)}
    except ValidationError as e:
        return {"status": "rejected", "message": "The plan was rejected: " + e.errors()[0]["msg"]}
    except ValueError as e:
        return {"status": "rejected", "message": str(e)}
    except urllib.error.HTTPError as e:
        return {"status": "error", "message": f"The AI service returned error {e.code}. Check the key, model and free limits."}
    except (RuntimeError, OSError, KeyError) as e:
        return {"status": "error", "message": str(e)}

async def ask(request):
    try:
        body = await request.json()
        q = str(body["question"]).strip()
    except Exception:
        return JSONResponse({"status": "error", "message": "Send a question."}, 400)
    if not 0 < len(q) <= 500:
        return JSONResponse({"status": "error", "message": "Question must be 1-500 characters."}, 400)
    return JSONResponse(await run_in_threadpool(answer, q, body.get("previous")))

static = Path(__file__).resolve().parents[1] / "static"
app = Starlette(routes=[Route("/api/ask", ask, methods=["POST"]), Mount("/", StaticFiles(directory=static, html=True))])
