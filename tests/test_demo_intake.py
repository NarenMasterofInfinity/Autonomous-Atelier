from io import BytesIO

import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest
from test_ui import app_source

from editorial_studio.content.ledger import ProvenanceLedger
from editorial_studio.core.jobs import Command, IngestStoryCommand, ModelCommand, Queue
from editorial_studio.llm.contracts import TextRequest
from editorial_studio.photos.pipeline import ingest_story
from editorial_studio.ui.intake import import_body, inspect_uploads, story_from_draft


def uploads():
    files = []
    for colour in ("red", "blue"):
        out = BytesIO()
        Image.new("RGB", (700, 600), colour).save(out, format="PNG")
        files.append((colour + ".png", out.getvalue()))
    return files


def prepared():
    images, errors = inspect_uploads(uploads())
    assert not errors
    draft = dict(
        id="demo-article",
        title="  The view from here  ",
        deck="A short introduction.",
        body="Exact first paragraph.\n\nSecond paragraph, unchanged.\n",
        author="Demo editor",
    )
    credits = {
        image.digest: (f"https://example.test/{image.name}", f"Credit {i}")
        for i, image in enumerate(images)
    }
    return draft, images, credits


def test_uploaded_images_and_copy_preserve_order_and_individual_credits(store, context):
    draft, images, credits = prepared()
    story = story_from_draft(draft, images, credits)
    assert [p.filename for p in story.photos] == ["red.png", "blue.png"]
    assert [p.credit for p in story.photos] == ["Credit 0", "Credit 1"]
    result = ingest_story(store, context, story)
    ledger = ProvenanceLedger(store, context.project_id)
    assert ledger.get(result.title_block_id).source_text == draft["title"]
    assert ledger.get(result.body_block_id).source_text == draft["body"]
    assert len(result.photo_assessment_ids) == 2


def test_invalid_uploads_and_text_produce_actionable_errors():
    files = uploads()
    _, errors = inspect_uploads([("bad.png", b"not an image"), files[0], files[0]])
    assert any("cannot be decoded" in x for x in errors)
    assert any("uploaded twice" in x for x in errors)
    assert inspect_uploads(files * 11)[1]
    assert (
        import_body(b"\xef\xbb\xbfParagraph one.\r\n\r\nParagraph two.")
        == "Paragraph one.\r\n\r\nParagraph two."
    )
    with pytest.raises(ValueError, match="UTF-8"):
        import_body(b"\xff\xfe")
    with pytest.raises(ValueError, match="empty"):
        import_body(b" \n")


def test_missing_input_is_blocked_before_enqueue():
    draft, images, credits = prepared()
    draft["title"] = " "
    with pytest.raises(ValueError, match="a title"):
        story_from_draft(draft, images, credits)
    draft["title"] = "Title"
    credits[images[0].digest] = ("", "")
    with pytest.raises(ValueError, match="a source"):
        story_from_draft(draft, images, credits)


def test_repeated_submission_and_retry_are_scoped_to_local_preparation(store):
    draft, images, credits = prepared()
    story = story_from_draft(draft, images, credits)
    command = Command(
        id="stable-intake", project_id="demo", payload=IngestStoryCommand(story=story)
    )
    queue = Queue(store)
    assert queue.submit_once(command)
    assert not queue.submit_once(command.model_copy(update={"created_at": command.created_at}))
    assert len(queue.list("demo")) == 1
    assert queue.activity("demo")[0].kind == "ingest_story"
    with pytest.raises(ValueError, match="different inputs"):
        queue.submit_once(command.model_copy(update={"project_id": "other"}))
    with pytest.raises(PermissionError):
        queue.retry_ingestion(command.id, "other")
    with pytest.raises(ValueError):
        queue.retry_ingestion(command.id, "demo")
    with store.connection() as db:
        db.execute("UPDATE commands SET status='failed' WHERE id=?", (command.id,))
    queue.retry_ingestion(command.id, "demo")
    assert queue.activity("demo")[0].status == "queued"
    paid = Command(
        id="paid-job",
        project_id="demo",
        payload=ModelCommand(
            request=TextRequest(
                model="fixture", prompt="test", reasoning_effort="medium", max_output_tokens=32
            )
        ),
    )
    queue.submit(paid)
    with store.connection() as db:
        db.execute("UPDATE commands SET status='failed' WHERE id=?", (paid.id,))
    with pytest.raises(ValueError, match="local story"):
        queue.retry_ingestion(paid.id, "demo")
    assert store.projects() == ["demo"]


def test_demo_form_saves_once_and_preserves_draft_across_tabs(store):
    draft, images, _ = prepared()
    app = AppTest.from_string(app_source(store.root), default_timeout=20).run()
    next(r for r in app.radio if r.label == "Workspace step").set_value("Add material").run()
    project = app.sidebar.text_input[0].value
    base = f"intake:{project}:"
    app.session_state[base + "images"] = images
    for key in ("title", "deck", "body", "author"):
        app.session_state[base + key] = draft[key]
    app.run()
    next(b for b in app.button if b.label == "Save story and analyse images").click().run()
    assert not app.exception
    assert len(Queue(store).list(project)) == 1
    assert all(
        photo.credit == "" for photo in Queue(store).list(project)[0].command.payload.story.photos
    )
    assert not any("credit" in field.label.lower() for field in app.text_input)
    next(b for b in app.button if b.label == "Save story and analyse images").click().run()
    assert len(Queue(store).list(project)) == 1
    app.session_state["next_workspace_tab"] = "Logs & Telemetry"
    app.run()
    assert not any(x.label == "Story body" for x in app.text_area)
    app.session_state["next_workspace_tab"] = "Inputs"
    app.run()
    assert next(x for x in app.text_area if x.label == "Story body").value == draft["body"]
    assert len(app.session_state[base + "images"]) == 2
    app.sidebar.text_input[0].set_value("another-demo-project").run()
    next(r for r in app.radio if r.label == "Workspace step").set_value("Add material").run()
    assert next(x for x in app.text_area if x.label == "Story body").value == ""
    app.sidebar.text_input[0].set_value(project).run()
    assert next(x for x in app.text_area if x.label == "Story body").value == draft["body"]
    assert len(app.session_state[base + "images"]) == 2
    assert not app.exception


def test_lazy_tabs_do_not_load_exports_while_editing(store):
    from unittest.mock import patch

    with patch(
        "editorial_studio.app.export_view", side_effect=AssertionError("hidden export loaded")
    ):
        app = AppTest.from_string(app_source(store.root), default_timeout=20).run()
        assert not app.exception
        assert len(app.get("download_button")) == 0


def test_worker_prepares_local_material_without_provider_credentials(store, pricing):
    from editorial_studio.llm.gateway import Gateway
    from editorial_studio.llm.provider import LocalOnlyProvider
    from editorial_studio.settings import Settings
    from editorial_studio.worker import process_one

    draft, images, credits = prepared()
    story = story_from_draft(draft, images, credits)
    queue = Queue(store)
    command = Command(project_id="offline-demo", payload=IngestStoryCommand(story=story))
    queue.submit(command)
    gateway = Gateway(store, LocalOnlyProvider(), pricing)
    assert process_one(queue, gateway, "offline-worker", Settings(data_root=store.root))
    assert queue.activity("offline-demo")[0].status == "completed"
    paid = Command(
        project_id="offline-demo",
        payload=ModelCommand(
            request=TextRequest(
                model="gpt-6-luna",
                prompt="fixture",
                reasoning_effort="medium",
                max_output_tokens=32,
            )
        ),
    )
    queue.submit(paid)
    assert process_one(queue, gateway, "offline-worker", Settings(data_root=store.root))
    job = queue.activity("offline-demo")[0]
    assert job.status == "failed" and "credentials are missing" in job.error


def test_credit_is_optional_and_blank_metadata_survives_ingestion(store, context):
    from editorial_studio.photos.models import PhotoAssessment, PhotoInput

    draft, images, _ = prepared()
    story = story_from_draft(draft, images)
    assert all(photo.credit == "" for photo in story.photos)
    payload = story.photos[0].model_dump()
    payload.pop("credit")
    assert PhotoInput.model_validate(payload).credit == ""
    result = ingest_story(store, context, story)
    assert all(
        store.get("photo", key, PhotoAssessment).credit == "" for key in result.photo_assessment_ids
    )
