import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, config, dialog, store, tts, welcome
from .langs import COMMODITIES, GRAIN_NAMES, LANGS

BASE_DIR = Path(__file__).resolve().parent
VERSION = "1.0.0"


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.init_db()
    yield
    await ai.close()


app = FastAPI(
    title="HISSA - Voice-first ration companion",
    description="A no-secret-key voice app with optional free-tier AI and simulated ePoS records.",
    version=VERSION, lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


class Limiter:
    """Small in-memory sliding window per client, so one tester cannot burn the shared free-tier AI quota."""

    def __init__(self, limit: int, seconds: int):
        self.limit, self.seconds, self.hits = limit, seconds, defaultdict(deque)

    def __call__(self, request: Request) -> None:
        who = request.client.host if request.client else "anon"
        now, q = time.monotonic(), self.hits[who]
        while q and now - q[0] > self.seconds:
            q.popleft()
        if len(q) >= self.limit:
            raise HTTPException(status_code=429, detail="Too many requests. Please slow down for a moment.")
        q.append(now)


limit_command = Limiter(90, 60)
limit_audio = Limiter(25, 60)
limit_tts = Limiter(120, 60)
limit_create = Limiter(15, 3600)


@app.exception_handler(store.StoreError)
async def store_error(_: Request, exc: store.StoreError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


class Member(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    role: str = Field(default="Member", max_length=24)
    location: str = Field(min_length=1, max_length=40)
    language: str = "hi"
    is_home: bool = False


class HouseholdIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    home_state: str = Field(default="India", max_length=40)
    card_type: str = "PHH"
    persons: int = Field(default=4, ge=1, le=20)
    members: list[Member] = Field(min_length=1, max_length=store.MAX_MEMBERS)
    simulate: bool = True


class JoinIn(BaseModel):
    code: str = Field(min_length=3, max_length=20)


class CommandIn(BaseModel):
    transcript: str = Field(min_length=1, max_length=500)
    member_id: str = Field(max_length=20)
    language: str = "hi"
    context: Optional[dict[str, Any]] = None


class ConfirmIn(BaseModel):
    draft: dict
    language: str = "hi"


class WelcomeIn(BaseModel):
    transcript: str = Field(min_length=1, max_length=300)
    language: str = "hi"
    context: Optional[dict[str, Any]] = None


class UndoIn(BaseModel):
    batch_id: str = Field(max_length=40)
    member_id: Optional[str] = Field(default=None, max_length=20)


class OfficialIn(BaseModel):
    commodity: str
    quantity: float
    location: str = Field(min_length=1, max_length=40)
    transaction_date: Optional[str] = None


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=900)
    language: str = "hi"


def _household(code: str) -> dict:
    hh = store.get_household(code)
    if not hh:
        raise HTTPException(status_code=404, detail="Household not found. Check the code.")
    return hh


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(BASE_DIR / "static" / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/health")
def health():
    return {
        "status": "ok", "app": "HISSA", "version": VERSION, "secrets_required": False,
        "ai": ai.status(), "neural_tts": tts.available(),
    }


@app.get("/api/config")
def api_config():
    return {
        "languages": [{"code": c, "native": v["native"], "recog": v["recog"], "beta": v["beta"]} for c, v in LANGS.items()],
        "grains": GRAIN_NAMES, "commodities": list(COMMODITIES), "demo_code": store.DEMO_CODE,
        "demo_tools": config.DEMO_TOOLS,
        "capabilities": {"ai_nlu": bool(ai.providers()), "ai_stt": bool(ai.providers()), "neural_tts": tts.available()},
    }


@app.post("/api/households", dependencies=[Depends(limit_create)])
def create_household(body: HouseholdIn):
    code = store.create_household(body.model_dump())
    return {"code": code, "state": store.get_state(code)}


@app.post("/api/households/join")
def join_household(body: JoinIn):
    code = store.norm_code(body.code)
    state = store.get_state(code)
    if not state:
        raise HTTPException(status_code=404, detail="Household not found. Check the code.")
    return {"code": code, "state": state}


@app.get("/api/households/{code}/state")
def get_state(code: str):
    state = store.get_state(code)
    if not state:
        raise HTTPException(status_code=404, detail="Household not found")
    return state


@app.get("/api/households/{code}/version")
def get_version(code: str):
    return {"version": _household(code)["version"]}


@app.post("/api/households/{code}/members")
def add_member(code: str, body: Member):
    _household(code)
    member = store.add_member(code, body.model_dump())
    return {"member": member, "state": store.get_state(code)}


@app.put("/api/households/{code}/entitlements")
def put_entitlements(code: str, body: dict[str, float]):
    _household(code)
    store.set_entitlements(code, body)
    return store.get_state(code)


@app.post("/api/welcome/command", dependencies=[Depends(limit_command)])
def welcome_command(request: Request, body: WelcomeIn):
    pending = (body.context or {}).get("pending")
    if isinstance(pending, dict) and pending.get("kind") == "create":
        limit_create(request)
    return welcome.handle(body.transcript, body.language, body.context)


@app.post("/api/households/{code}/command", dependencies=[Depends(limit_command)])
async def command(code: str, body: CommandIn):
    _household(code)
    return await dialog.handle(code, body.member_id, body.transcript, body.language, body.context)


@app.post("/api/households/{code}/confirm", dependencies=[Depends(limit_command)])
async def confirm(code: str, body: ConfirmIn):
    _household(code)
    return await dialog.confirm(code, body.draft, body.language)


@app.post("/api/households/{code}/undo")
def undo(code: str, body: UndoIn):
    _household(code)
    store.void_batch(code, body.batch_id, body.member_id)
    return store.get_state(code)


@app.post("/api/households/{code}/reset")
def reset(code: str):
    _household(code)
    store.reset_household(code)
    return store.get_state(code)


@app.post("/api/households/{code}/official")
def simulate_official(code: str, body: OfficialIn):
    _household(code)
    store.add_official(code, body.model_dump())
    return store.get_state(code)


@app.get("/api/households/{code}/grievance")
def grievance(code: str, member_id: str = "", category: str = "other", statement: str = ""):
    _household(code)
    return store.build_grievance(code, member_id, category, statement[:300])


@app.get("/api/households/{code}/export.csv")
def export_csv(code: str):
    _household(code)
    return PlainTextResponse(store.export_csv(code), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="hissa-{store.norm_code(code)}.csv"'})


@app.post("/api/stt", dependencies=[Depends(limit_audio)])
async def speech_to_text(request: Request, language: str = "hi"):
    if not ai.providers():
        raise HTTPException(status_code=503, detail="AI transcription is not configured on this server.")
    audio = await request.body()
    if not audio or len(audio) > config.MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio is empty or too long.")
    mime = (request.headers.get("content-type") or "audio/webm").split(";")[0] or "audio/webm"
    result = await ai.transcribe(audio, mime, language)
    if result is None:
        raise HTTPException(status_code=502, detail="Transcription is unavailable right now. Try the keyboard.")
    return result


@app.post("/api/tts", dependencies=[Depends(limit_tts)])
async def text_to_speech(body: TtsIn):
    audio = await tts.synthesize(body.text, body.language)
    if audio is None:
        raise HTTPException(status_code=503, detail="Neural voice is unavailable; use the device voice.")
    return Response(content=audio, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=3600"})
