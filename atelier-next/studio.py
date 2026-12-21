"""Local FastAPI service. Serve only the built studio and explicitly listed media."""

import hashlib, json, os, sqlite3, re
from contextlib import closing
from pathlib import Path
from io import BytesIO
from fastapi import BackgroundTasks
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from dotenv import dotenv_values
from PIL import Image
from pydantic import BaseModel, Field
from typing import Literal
import subprocess
from publication import plan_book, Writing
from refinement import refine
from finishing import finish_print
import feature
import feature_art
from exploration import explore, finish_direction, judge
from proof import normalize, render, local_revision
from director import propose, MODEL, FALLBACK, RATES, EFFORT, DesignFailure

ROOT = Path(__file__).resolve().parent
HOME = Path(os.getenv("ATELIER_HOME", ROOT / ".runtime"))
HOME.mkdir(exist_ok=True, parents=True)
DB = HOME / "atelier.sqlite"
ORIGINAL = ROOT.parent / "data/projects"
config = {**dotenv_values(ROOT.parent / ".env"), **os.environ}
KEY = config.get("OPENAI_API_KEY") or config.get("OPENAI_KEY")
if config.get("MOMENTS_DISABLE_AI") == "1" or config.get("ATELIER_OFFLINE") == "1":
    KEY = None
refs = {
    r["id"]: r
    for r in json.loads((ROOT / "references.json").read_text())
    if (ROOT.parent / "data/references" / (r["id"] + ".jpg")).is_file()
}
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
with closing(sqlite3.connect(DB)) as db:
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS enlargements(
            source TEXT PRIMARY KEY, url TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS jobs(
            version INTEGER PRIMARY KEY REFERENCES versions(id),
            fingerprint TEXT NOT NULL, state TEXT NOT NULL, payload TEXT
        );
        UPDATE jobs SET state='interrupted' WHERE state='running';
        """
    )
    db.executescript(
        "CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY, mime TEXT, body BLOB); CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY, title TEXT, snapshot TEXT, saved TEXT DEFAULT CURRENT_TIMESTAMP);"
    )


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.method == "POST" and (
        request.headers.get("x-atelier") != "studio"
        or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
    ):
        return Response(status_code=403)
    return await call_next(request)


def ref_path(key):
    if key not in refs:
        raise HTTPException(404)
    return ROOT.parent / "data/references" / (key + ".jpg")


@app.get("/api/references")
def catalog():
    return list(refs.values())


@app.get("/api/references/{key}")
def reference(key: str):
    return FileResponse(ref_path(key))


def store_photo(raw):
    try:
        with Image.open(BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as image:
            mime = Image.MIME[image.format]
            image.verify()
    except (OSError, KeyError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "Use a valid JPEG, PNG or WebP image.")
    key = hashlib.sha256(raw).hexdigest()
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("INSERT OR IGNORE INTO assets VALUES(?,?,?)", (key, mime, raw))
    return "/api/assets/" + key


@app.post("/api/assets")
async def upload(request: Request):
    return {"url": store_photo(await request.body())}


@app.get("/api/assets/{key}")
def asset(key: str):
    with closing(sqlite3.connect(DB)) as db:
        row = db.execute("SELECT mime,body FROM assets WHERE id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Missing project image.")
    return Response(row[1], media_type=row[0])


def photo_bytes(url):
    if url in [
        "/sample/rocket.jpg",
        "/sample/astronaut.png",
        "/sample/hubble_deep_field.jpg",
    ]:
        return (ROOT / "public" / url[1:]).read_bytes()
    if re.fullmatch(r"/api/assets/[a-f0-9]{64}", url):
        return asset(url.split("/")[-1]).body
    raise HTTPException(422, "Photo must be a local studio asset.")


@app.get("/api/versions")
def versions():
    with closing(sqlite3.connect(DB)) as db:
        db.row_factory = sqlite3.Row
        return [
            dict(r)
            for r in db.execute(
                "SELECT id,title,saved,state FROM versions LEFT JOIN jobs ON jobs.version=versions.id ORDER BY id DESC"
            )
        ]


@app.post("/api/versions")
def save(snapshot: dict):
    try:
        book = snapshot["book"]
        for photo in book["photos"]:
            photo_bytes(photo["url"])
        title = book["title"].strip() or "Untitled"
    except (KeyError, AttributeError, TypeError):
        raise HTTPException(422, "Invalid book.")
    with closing(sqlite3.connect(DB)) as db, db:
        return {
            "id": db.execute(
                "INSERT INTO versions(title,snapshot) VALUES(?,?)",
                (title, json.dumps(snapshot)),
            ).lastrowid
        }


@app.get("/api/versions/{key}")
def load(key: int):
    with closing(sqlite3.connect(DB)) as db:
        row = db.execute("SELECT snapshot FROM versions WHERE id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Version unavailable.")
    snapshot = json.loads(row[0])
    job = job_state(key)
    if job:
        snapshot["job"] = job
        if job["state"] == "ready" and not (
            job["result"].get("refinement")
            or job["result"].get("publication")
            or job["result"].get("exploration")
        ):
            snapshot.setdefault("runs", {})[str(snapshot["current"])] = job["result"]
    return snapshot


def job_state(version):
    with closing(sqlite3.connect(DB)) as db:
        row = db.execute(
            "SELECT state,payload FROM jobs WHERE version=?", (version,)
        ).fetchone()
    if not row:
        return None
    return {"state": row[0], **json.loads(row[1] or "{}")}


@app.get("/api/runs/{version}")
def job(version: int):
    state = job_state(version)
    if not state:
        raise HTTPException(404, "Generation not found.")
    return state


def wonderla():
    file = ORIGINAL / "studio.sqlite3"
    if not file.is_file():
        return None
    with closing(sqlite3.connect(file.as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute(
            "SELECT payload FROM records WHERE kind='automatic_magazine' AND id='automatic-wonderla-v3' AND project_id='m10a-references'"
        ).fetchone()
    return json.loads(row[0]) if row else None


@app.get("/api/status")
def status():
    return {
        "model": MODEL if KEY else None,
        "proof": True,
        "storyboard": True,
        "photoFeature": True,
        "explore": True,
        "judge": True,
        "refine": True,
        "redesign": True,
        "wonderla": bool(wonderla()),
        "inputRate": RATES[MODEL][0],
        "outputRate": RATES[MODEL][1],
        "fallback": FALLBACK,
        "fallbackRates": RATES[FALLBACK],
        "effort": EFFORT,
    }


@app.post("/api/wonderla")
def example():
    source = wonderla()
    if not source:
        raise HTTPException(404, "Wonderla source unavailable.")
    with closing(
        sqlite3.connect((ORIGINAL / "studio.sqlite3").as_uri() + "?mode=ro", uri=True)
    ) as db:

        def raw(key):
            row = db.execute(
                "SELECT sha256 FROM assets WHERE id=? AND project_id='m10a-references'",
                (key,),
            ).fetchone()
            if not row or not re.fullmatch("[a-f0-9]{64}", row[0]):
                raise HTTPException(404)
            return (ORIGINAL / "m10a-references/blobs" / row[0]).read_bytes()

        return {
            "title": "Wonderla Adventures",
            "story": raw(source["original_text_asset_id"])
            .decode()
            .partition("\n\n")[2]
            .strip()
            .replace(" Water rides", "\n\nWater rides"),
            "photos": [
                {"name": f"Wonderla {i+1}", "url": store_photo(raw(key))}
                for i, key in enumerate(source["original_photo_asset_ids"])
            ],
        }


class Brief(BaseModel):
    title: str = Field(max_length=64)
    text: str = Field(max_length=500)
    photo: str | None = None
    second: str | None = None
    references: list[str] = Field(max_length=3)
    allow_sol: bool = False
    mode: Literal[
        "generate",
        "local",
        "critique",
        "book",
        "explore",
        "judge",
        "complete",
        "refine",
        "redesign",
    ] = "generate"
    source: dict | None = None
    writing: Writing = "original"
    note: str = Field(default="", max_length=360)
    print_review: bool = False
    photo_feature: bool = False
    typography: bool = False
    target: int | None = Field(default=None, ge=0, le=7)
    selection: int | None = Field(default=None, ge=0, le=2)


@app.post("/api/design")
def design(brief: Brief):
    if not KEY and brief.mode != "local":
        raise HTTPException(503, "AI is disabled. Local directions remain available.")
    if brief.mode in ("book", "explore", "judge", "complete", "refine", "redesign"):
        raise HTTPException(422, "Use a saved book version.")
    photo = photo_bytes(brief.photo) if brief.photo else None
    images = [ref_path(k).read_bytes() for k in brief.references]
    second = photo_bytes(brief.second) if brief.second else None
    try:
        proof = None
        if brief.mode != "generate":
            if not brief.source:
                raise HTTPException(422, "Select a design first.")
            proof = render(
                normalize(brief.source), brief.title, brief.text, photo, second
            )
            if brief.mode == "local":
                return local_revision(proof, brief.title, brief.text, photo, second)
        result = propose(
            KEY,
            brief.title,
            brief.text,
            photo,
            images,
            second,
            allow_sol=brief.allow_sol,
            proof=proof,
        )
        if proof:
            result["checks"] = [proof["metrics"]]
            try:
                after = render(
                    result["designs"][1], brief.title, brief.text, photo, second
                )
                result["checks"].append(after["metrics"])
            except (subprocess.SubprocessError, OSError, ValueError):
                result["critique"] += " The revised proof could not be measured."
        return result
    except (subprocess.SubprocessError, FileNotFoundError):
        raise HTTPException(
            503, "Print proof unavailable. Check Node and Chrome on the studio server."
        )
    except DesignFailure as exc:
        raise HTTPException(502, str(exc)) from exc
    except (OSError, ValueError):
        raise HTTPException(422, "Could not prepare the spread photos.")


def print_assets(plan, book):
    """Generate 2x print derivatives only for low-sampling placements. Originals stay in the book."""
    python = os.environ.get("ATELIER_PHOTO_PYTHON")
    if not python:
        return
    for frame in plan["spreads"]:
        source = book["photos"][frame["photos"][0]]["url"]
        raw = photo_bytes(source)
        image = next(l for l in frame["scene"]["layers"] if l["kind"] == "photo")
        with Image.open(BytesIO(raw)) as im:
            w, h = im.size
        ppi = min(w / (3 * image["w"]), h / (2 * image["h"])) * 25.4 / image["zoom"]
        frame["nativePpi"] = round(ppi)
        if ppi >= 250:
            continue
        key = "fsrcnn2-v1-" + hashlib.sha256(raw).hexdigest()
        with closing(sqlite3.connect(DB)) as db:
            prior = db.execute(
                "SELECT url FROM enlargements WHERE source=?", (key,)
            ).fetchone()
        if prior:
            frame["printPhoto"] = prior[0]
            continue
        try:
            result = subprocess.run(
                [python, str(ROOT / "feature_images.py")],
                input=raw,
                capture_output=True,
                timeout=60,
                check=True,
                env={
                    k: os.environ[k]
                    for k in ("PATH", "HOME", "LANG")
                    if k in os.environ
                },
            )
            if result.stdout == raw:
                continue
            url = store_photo(result.stdout)
        except (subprocess.SubprocessError, OSError, HTTPException):
            continue
        with closing(sqlite3.connect(DB)) as db, db:
            db.execute("INSERT OR REPLACE INTO enlargements VALUES(?,?)", (key, url))
        frame["printPhoto"] = url


def make_feature(book, brief):
    if brief.writing != "create":
        raise ValueError("Photo features write from notes.")
    direction = feature.direct(
        KEY, book, [ref_path(k).read_bytes() for k in brief.references], photo_bytes
    )
    decision = None
    error = None
    if (
        os.environ.get("ATELIER_PHOTO_PYTHON")
        and (ROOT.parent / "data/models/mobile_sam.pt").exists()
    ):
        try:
            art = feature_art.commission(KEY, book, direction, photo_bytes)
            if art:
                feature_art.attach(book, direction, art, photo_bytes)
        except (DesignFailure, OSError, subprocess.SubprocessError, ValueError) as exc:
            direction["artNotice"] = "Illustration unavailable. Using original frames."
            for attempt in getattr(exc, "attempts", []):
                direction["attempts"].append(attempt)
                for k in ("input", "output", "estimate"):
                    direction[k] += attempt.get(k, 0)
    if brief.print_review:
        try:
            decision = feature.compare(KEY, book, direction, photo_bytes, render)
        except (DesignFailure, OSError, subprocess.SubprocessError, ValueError) as exc:
            error = "Visual comparison unavailable. Showing the first composition."
            for attempt in getattr(exc, "attempts", []):
                direction["attempts"].append(attempt)
                for k in ("input", "output", "estimate"):
                    direction[k] += attempt.get(k, 0)
    result = feature.select_feature(book, direction, photo_bytes, decision)
    if error:
        result["reviewNotice"] = error
    print_assets(result, book)
    return result


def finish(version, brief):
    try:
        if brief.mode in ("book", "explore", "judge", "complete", "refine", "redesign"):
            snapshot = load(version)
            try:
                if brief.mode in ("refine", "redesign"):
                    result = refine(
                        KEY,
                        snapshot,
                        photo_bytes,
                        render,
                        redesign=brief.mode == "redesign",
                        typography=brief.typography,
                        target=brief.target,
                        note=brief.note,
                    )
                elif brief.mode == "book" and brief.photo_feature:
                    result = make_feature(snapshot["book"], brief)
                elif brief.mode == "judge":
                    result = judge(
                        KEY, snapshot["book"], snapshot["trial"], photo_bytes, render
                    )
                elif brief.mode == "complete":
                    if brief.selection is None or not snapshot.get("trial"):
                        raise HTTPException(422, "No matching exploration found.")
                    result = finish_direction(
                        KEY,
                        snapshot["book"],
                        snapshot["trial"],
                        brief.selection,
                        photo_bytes,
                        render,
                    )
                else:
                    planner = explore if brief.mode == "explore" else plan_book
                    result = planner(
                        KEY,
                        snapshot["book"],
                        [ref_path(k).read_bytes() for k in brief.references],
                        photo_bytes,
                        writing=brief.writing,
                        **({"note": brief.note} if brief.mode == "explore" else {}),
                    )
                    if brief.mode == "book" and brief.print_review:
                        result = finish_print(
                            KEY, snapshot["book"], result, photo_bytes, render
                        )
            except (subprocess.SubprocessError, FileNotFoundError):
                raise HTTPException(
                    503,
                    "Could not render the selected direction. Check Node and Chrome.",
                )
            except DesignFailure as exc:
                raise HTTPException(502, str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(422, str(exc))
        else:
            result = design(brief)
        state = "ready"
        payload = {"result": {**result, "references": brief.references}}
    except HTTPException as exc:
        state = "failed"
        payload = {
            "message": exc.detail,
            "attempts": getattr(exc.__cause__, "attempts", []),
        }
    except Exception:
        state = "failed"
        payload = {"message": "The studio could not finish this request."}
    payload["mode"] = brief.mode
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute(
            "UPDATE jobs SET state=?,payload=? WHERE version=?",
            (state, json.dumps(payload), version),
        )


@app.post("/api/runs/{version}", status_code=202)
def start(version: int, brief: Brief, tasks: BackgroundTasks):
    if not KEY and brief.mode != "local":
        raise HTTPException(503, "AI is disabled.")
    fingerprint = hashlib.sha256(brief.model_dump_json().encode()).hexdigest()
    with closing(sqlite3.connect(DB)) as db, db:
        row = db.execute(
            "SELECT snapshot FROM versions WHERE id=?", (version,)
        ).fetchone()
        if not row or not isinstance(json.loads(row[0]).get("current"), int):
            raise HTTPException(404, "Missing spread checkpoint.")
        inserted = db.execute(
            "INSERT OR IGNORE INTO jobs(version,fingerprint,state,payload) VALUES(?,?,'running',?)",
            (version, fingerprint, json.dumps({"mode": brief.mode})),
        ).rowcount
        if (
            not inserted
            and db.execute(
                "SELECT fingerprint FROM jobs WHERE version=?", (version,)
            ).fetchone()[0]
            != fingerprint
        ):
            raise HTTPException(409, "This version already has a different generation.")
    if inserted:
        tasks.add_task(finish, version, brief)
    return job(version)


@app.post("/api/pdf")
def download_pdf(snapshot: dict):
    import base64

    pages = snapshot.get("pages")
    if not isinstance(pages, list) or not pages:
        raise HTTPException(422, "Add a page before downloading.")
    assets = {}
    for page in pages:
        if not isinstance(page, dict):
            raise HTTPException(422, "Invalid page.")
        for name in ("img", "second"):
            image = page.get(name)
            if image is None:
                continue
            if not isinstance(image, dict) or not isinstance(image.get("url"), str):
                raise HTTPException(422, "Invalid photo.")
            url = image["url"]
            if url not in assets:
                data = photo_bytes(url)
                assets[url] = dict(
                    body=base64.b64encode(data).decode(),
                    mime=Image.MIME[Image.open(BytesIO(data)).format],
                )
    try:
        result = subprocess.run(
            ["node", "render-proof.mjs", "--book"],
            cwd=ROOT,
            input=json.dumps(dict(snapshot=snapshot, assets=assets)).encode(),
            capture_output=True,
            timeout=100,
            check=True,
        )
        if not result.stdout.startswith(b"%PDF-"):
            raise ValueError()
    except (OSError, subprocess.SubprocessError, ValueError):
        raise HTTPException(503, "PDF export failed. Check Chrome or use Print.")
    return Response(
        result.stdout,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="book.pdf"',
            "Cache-Control": "no-store",
        },
    )


app.mount("/", StaticFiles(directory=ROOT / "dist", html=True))
