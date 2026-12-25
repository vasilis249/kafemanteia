"""Web pages. Everything runs on the owner's computer."""

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import ROOT, photos
from .claude import KafemanteiaError
from .evaluate import CupLabels, Store
from .knowledge import KnowledgeBase

PAGES = ROOT / "web"


def label_app(store: Store) -> FastAPI:
    """The labelling page. It has no access to the app's answers."""
    app, kb = FastAPI(docs_url=None, redoc_url=None, openapi_url=None), KnowledgeBase()

    @app.exception_handler(KafemanteiaError)
    async def _(request, error):
        from fastapi.responses import JSONResponse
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
