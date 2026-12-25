"""Web pages. Everything runs on the owner's computer."""

import logging
import secrets
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import ROOT, photos
from .claude import Claude, KafemanteiaError
from .cup import read_cup, seen_list
from .evaluate import CupLabels, Store
from .knowledge import KnowledgeBase
from .reading import NOTE, SILENT

PAGES = ROOT / "web"


def label_app(store: Store) -> FastAPI:
    """The labelling page. It has no access to the app's answers."""
    app, kb = FastAPI(docs_url=None, redoc_url=None, openapi_url=None), KnowledgeBase()

    @app.exception_handler(KafemanteiaError)
    async def _(request, error):
        return JSONResponse({"detail": str(error)}, status_code=409)

    @app.get("/")
    def page():
        return FileResponse(PAGES / "label.html")

    @app.get("/api/symbols")
    def symbols():
        return [{"id": s.id, "el": s.name_el, "en": s.name_en, "looks": s.visual} for s in kb.symbols.values()]

    @app.get("/api/cups")
    def cups():
        return [{"cup": c, "photos": list(store.prepared(c)), "finished": store.labels(c).finished,
                 "labels": len(store.labels(c).shapes), "frozen": store.was_run(c)} for c in store.cups()]

    @app.get("/api/cups/{cup}/labels")
    def get_labels(cup: str) -> CupLabels:
        store.cup_folder(cup)
        return store.labels(cup)

    @app.put("/api/cups/{cup}/labels")
    def put_labels(cup: str, labels: CupLabels):
        unknown = {s.symbol for s in labels.shapes} - set(kb.symbols) - {"unclear", "other"}
        if unknown:
            raise HTTPException(422, f"Unknown symbols: {', '.join(sorted(unknown))}")
        store.save_labels(cup, labels)
        return {"saved": len(labels.shapes)}

    @app.get("/api/cups/{cup}/photos/{view}")
    def photo(cup: str, view: photos.View):
        path = store.prepared(cup).get(view)
        if not path:
            raise HTTPException(404)
        return FileResponse(path, headers={"Cache-Control": "no-store"})

    return app


# --- the page for phones --------------------------------------------------------------------------

MAX_BYTES = 30_000_000
KEEP_MINUTES = 30


class Cup:
    """One visitor's cup. Its photos live in memory until the reading is done."""

    def __init__(self):
        self.photos: dict[str, photos.Photo] = {}
        self.stage = "photos"  # photos, waiting, looking, writing, retake, done, error
        self.answer: dict | None = None
        self.touched = time.monotonic()


class ReadRequest(BaseModel):
    lang: Literal["el", "en"] = "el"
    name: str = Field("", max_length=40)
    keep_photos: bool = False


def cup_app(config: dict, passcode: str, make_claude=Claude, kept: Path = ROOT / "photos") -> FastAPI:
    app, kb = FastAPI(docs_url=None, redoc_url=None, openapi_url=None), KnowledgeBase()
    token, cups, one_guess = secrets.token_urlsafe(32), {}, threading.Lock()
    worker = ThreadPoolExecutor(max_workers=1)  # one paid reading at a time

    def signed_in(kafemanteia: str = Cookie("")):
        if not secrets.compare_digest(kafemanteia.encode(), token.encode()):
            raise HTTPException(401)

    def get_cup(cup_id: str) -> Cup:
        for old in [k for k, c in cups.items() if time.monotonic() - c.touched > KEEP_MINUTES * 60 and c.stage not in ("waiting", "looking", "writing")]:
            del cups[old]
        if cup_id not in cups:
            raise HTTPException(404)
        cups[cup_id].touched = time.monotonic()
        return cups[cup_id]

    @app.get("/")
    def page():
        return FileResponse(PAGES / "index.html")

    @app.post("/api/sign-in")
    def sign_in(guess: Annotated[str, Body(embed=True, max_length=100)], response: Response):
        with one_guess:  # wrong guesses are slow and one at a time
            if not secrets.compare_digest(guess.strip().encode(), passcode.encode()):
                time.sleep(app.state.wrong_guess_seconds)
                raise HTTPException(403)
        response.set_cookie("kafemanteia", token, httponly=True, samesite="strict")
        return {}

    app.state.wrong_guess_seconds = 1.0
    api = APIRouter(prefix="/api", dependencies=[Depends(signed_in)])

    @api.post("/cups")
    def new_cup():
        cup_id = secrets.token_urlsafe(12)
        cups[cup_id] = Cup()
        return {"id": cup_id, "views": photos.VIEWS, "least": photos.MIN_PHOTOS}

    @api.put("/cups/{cup_id}/photos/{view}")
    async def add_photo(cup_id: str, view: photos.View, request: Request, lang: Literal["el", "en"] = "el"):
        cup = get_cup(cup_id)
        if cup.stage not in ("photos", "retake"):
            raise HTTPException(409)
        body = bytearray()  # read by hand: form uploads would be written to a temporary file
        async for chunk in request.stream():
            body += chunk
            if len(body) > MAX_BYTES:
                raise HTTPException(413)
        photo = await run_in_threadpool(photos.load, view, bytes(body), config["photos"])
        cup.photos.pop(view, None)
        if not photo.problems:
            cup.photos[view] = photo
        return {"problems": photos.advice(photo, lang)}

    @api.post("/cups/{cup_id}/read")
    def start(cup_id: str, wish: ReadRequest):
        cup = get_cup(cup_id)
        if cup.stage not in ("photos", "retake"):
            raise HTTPException(409)
        if photos.missing_views(cup.photos):
            raise HTTPException(422)
        cup.stage = "waiting"
        worker.submit(work, cup, wish)
        return {}

    @api.get("/cups/{cup_id}")
    def status(cup_id: str):
        cup = get_cup(cup_id)
        return {"stage": cup.stage, "answer": cup.answer}

    def work(cup: Cup, wish: ReadRequest) -> None:
        claude = make_claude(config)
        try:
            cup.stage = "looking"
            loaded = [cup.photos[v] for v in photos.VIEWS if v in cup.photos]
            photos.check_framing(loaded, claude, config["photos"])
            bad = [p for p in loaded if p.problems]
            if bad:
                for p in bad:
                    del cup.photos[p.view]
                cup.answer, cup.stage = {p.view: photos.advice(p, wish.lang) for p in bad}, "retake"
                return
            if wish.keep_photos:
                photos.keep(loaded, kept / time.strftime("%Y-%m-%d_%H-%M-%S"))
            result = read_cup(loaded, kb, claude, config, wish.lang, wish.name.strip() or None, lambda stage: setattr(cup, "stage", stage))
            cup.answer = {"text": result.reading.text or SILENT[wish.lang], "note": NOTE[wish.lang], "saw": seen_list(result, kb),
                          "quiet": result.strategy.quiet_cup, "backup_model": claude.fallback_used}
            cup.stage = "done"
        except Exception as error:
            if not isinstance(error, KafemanteiaError):
                logging.getLogger("kafemanteia").exception("reading failed")
            cup.answer, cup.stage = {"error": str(error) if isinstance(error, KafemanteiaError) else ""}, "error"
        finally:
            if cup.stage != "retake":
                cup.photos.clear()
            print(f"Reading finished ({cup.stage}), about ${claude.usd:.2f}", flush=True)

    app.include_router(api)
    app.state.cups = cups
    return app


def home_address() -> str:
    """This computer's address on the home network. Nothing is sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return "localhost"
