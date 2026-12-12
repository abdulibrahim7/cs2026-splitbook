"""HTTP boundary. Run with python -m uvicorn app:app --port 8001."""
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from domain import Conflict, Entry, Mode, Track
from formats import TimingCSV
from service import ChangeReview, Debriefs, SaveComparison

WEB = Path(__file__).parent / "web"


class ImportForm(BaseModel):
    track: Track
    mode: Mode
    text: str = Field(max_length=4096)


class ReviewForm(BaseModel):
    action: Literal["review", "reopen"]


def create_app(path):
    api = FastAPI(title="Splitbook", version="1.0")
    book = Debriefs(path)
    api.mount("/static", StaticFiles(directory=WEB), name="assets")

    @api.exception_handler(LookupError)
    async def missing(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=404)

    @api.exception_handler(Conflict)
    async def conflict(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @api.get("/", include_in_schema=False)
    def index():
        return FileResponse(WEB / "index.html")

    @api.post("/api/debriefs", status_code=201)
    def create(entry: Entry):
        return book.run(SaveComparison(entry))

    @api.post("/api/import", status_code=201)
    def import_sheet(form: ImportForm):
        try:
            entry = TimingCSV.parse(form.track, form.mode, form.text)
        except ValidationError:
            raise HTTPException(422, "Provide three positive times per lap with up to three decimals.")
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        return book.run(SaveComparison(entry))

    @api.get("/api/debriefs")
    def recent():
        return book.recent()

    @api.get("/api/debriefs/{key}")
    def get(key: int):
        return book.get(key)

    @api.patch("/api/debriefs/{key}")
    def change(key: int, form: ReviewForm):
        return book.run(ChangeReview(key, form.action))

    @api.get("/api/debriefs/{key}/export")
    def export(key: int, kind: Literal["txt", "md"] = "txt"):
        return PlainTextResponse(book.export(key, kind), headers={
            "Content-Disposition": f'attachment; filename="debrief-{key}.{kind}"'})

    return api


app = create_app(os.getenv("SPLITBOOK_DB", "splitbook.sqlite"))
