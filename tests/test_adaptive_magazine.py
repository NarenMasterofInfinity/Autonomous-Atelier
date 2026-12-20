import base64
from io import BytesIO

import pymupdf
import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest
from test_m8_tournament import inputs as inputs

from editorial_studio.core.jobs import CreateMagazineCommand, Queue
from editorial_studio.llm.contracts import ProviderResult
from editorial_studio.llm.gateway import Gateway
from editorial_studio.llm.provider import LocalOnlyProvider
from editorial_studio.magazine.layouts import responsive_program
from editorial_studio.magazine.models import EditorialCheck, EditorialPlan, EditorialSection
from editorial_studio.magazine.service import (
    create_magazine,
    local_plan,
    prepare_editorial,
    reading_sections,
    text_chunks,
)
from editorial_studio.photos.models import PhotoInput, PreparedImage, StoryInput
from editorial_studio.photos.pipeline import ingest_story, png
from editorial_studio.photos.preparation import prepare_image
from editorial_studio.reference_studio.adaptive import photo_assignments


def image_input(size=(32, 48), mode="RGB"):
    image = Image.new(mode, size, "#8e7765")
    if mode == "RGBA":
        image.putalpha(128)
    return PhotoInput(
        filename="photo.png",
        data_base64=base64.b64encode(png(image)).decode(),
        source_uri="fixture",
    )


def test_long_source_and_tokens_are_partitioned_without_truncation():
    text = "  A paragraph.\n\n" * 1800 + "漢" * 18000 + " " + "a" * 15000
    chunks = list(text_chunks(text))
    assert "".join(c[2] for c in chunks) == text
    assert all(end - start <= 12000 for start, end, _ in chunks)
    pieces = reading_sections(text)
    assert "".join(pieces) == text
    assert max(map(len, pieces)) <= 2000
    assert "".join(s.body for s in local_plan("x" * 12000, 0).sections) == "x" * 12000


def test_ingestion_retains_transparency_and_accepts_text_only(store, context):
    story = ingest_story(
        store,
        context,
        StoryInput(
            id="alpha",
            title="A title",
            deck="A deck",
            body="A body",
            photos=[image_input(mode="RGBA")],
        ),
    )
    from editorial_studio.photos.models import PhotoAssessment

    photo = store.get("photo", story.photo_assessment_ids[0], PhotoAssessment)
    image = Image.open(BytesIO(store.read_blob(context.project_id, photo.source_asset_id)))
    assert image.mode == "RGBA" and image.getchannel("A").getextrema() == (128, 128)
    empty = ingest_story(
        store, context, StoryInput(id="text", title="Text", deck="Only", body="No image needed")
    )
    assert empty.photo_assessment_ids == [] and empty.author == ""


def test_real_restoration_keeps_original_and_reuses_cached_output(store, context):
    from editorial_studio.photos.pipeline import configuration
    from editorial_studio.settings import ROOT

    if not (ROOT / configuration()["restoration"]["path"]).exists():
        pytest.skip("Install the small restoration model")
    source = png(Image.new("RGB", (32, 32), "#887766"))
    asset = store.put_blob(context.project_id, source, "image/png")
    result = prepare_image(store, context, asset.id, scale=2)
    assert result.backend == "realesr-general-x4v3" and result.usable
    assert Image.open(
        BytesIO(store.read_blob(context.project_id, result.output_asset_id))
    ).size == (64, 64)
    assert store.read_blob(context.project_id, asset.id) == source
    assert prepare_image(store, context, asset.id, scale=2) == result
    assert len(store.list("prepared_image", PreparedImage, context.project_id)) == 1
    with pytest.raises((PermissionError, KeyError)):
        prepare_image(store, context.model_copy(update={"project_id": "another"}), asset.id)


def test_photo_assignment_considers_the_collection_not_upload_order(store, context, inputs):
    identity, _ = inputs
    story = ingest_story(
        store,
        context,
        StoryInput(
            id="assign",
            title="Trip",
            deck="Our photographs",
            body="A day together.",
            photos=[image_input((100, 800)), image_input((1200, 700))],
        ),
    )
    program = responsive_program(store, context.project_id, story, identity, variant=1)
    program.slots = [s for s in program.slots if s.role != "photo" or s.photo_index == 0]
    from editorial_studio.contracts.models import NormalizedRegion

    next(
        n for n in program.proposal.graph.nodes if n.id == "sequence-0"
    ).target_region = NormalizedRegion(x=0.05, y=0.05, width=180 / 420, height=100 / 297)
    assignment = photo_assignments(store, context.project_id, story, program)
    assert assignment[0] == 1


def test_rejected_paraphrase_falls_back_to_complete_source(
    store, context, pricing, provider_factory
):
    text = "We met at the park in 2024. Nobody left before sunset."
    plan = EditorialPlan(
        title="Together",
        sections=[
            EditorialSection(
                title="Together",
                deck="An evening",
                body="We met at the park in 2024. Everybody left before sunset.",
            )
        ],
        rationale="A concise account",
    )
    provider = provider_factory(
        [
            ProviderResult(visible_text=plan.model_dump_json()),
            ProviderResult(
                visible_text=EditorialCheck(
                    accepted=False, issues=["Negation reversed"]
                ).model_dump_json()
            ),
        ]
    )
    gateway = Gateway(store, provider, pricing)
    asset = store.put_blob(context.project_id, text.encode(), "text/plain")
    revisions = prepare_editorial(gateway, context, text, asset.id, [])
    assert provider.calls == 2 and not revisions[0].model_edited
    assert "".join(s.body for s in revisions[0].plan.sections) == text
    assert "Negation reversed" in revisions[0].findings
    assert prepare_editorial(gateway, context, text, asset.id, []) == revisions
    assert provider.calls == 2


def test_automatic_ui_needs_only_story_and_deduplicates_submission(store):
    from test_ui import app_source

    app = AppTest.from_string(app_source(store.root), default_timeout=20).run()
    next(t for t in app.text_area if t.label == "Your story").set_value(
        "Our final college day together."
    ).run()
    next(b for b in app.button if b.label == "Create magazine").click().run()
    assert not app.exception
    jobs = Queue(store).list()
    assert len(jobs) == 1 and isinstance(jobs[0].command.payload, CreateMagazineCommand)
    assert jobs[0].command.payload.photos == []
    next(b for b in app.button if b.label == "Create magazine").click().run()
    assert len(Queue(store).list()) == 1
    assert not any(
        t.label in {"Story title", "Author / byline", "Photo source"} for t in app.text_input
    )


def test_source_only_magazine_exports_and_replays_without_provider_work(store, context, pricing):
    gateway = Gateway(store, LocalOnlyProvider(), pricing)
    command = CreateMagazineCommand(
        text="An afternoon at the park. We stayed together until sunset and shared our college memories."
    )
    result = create_magazine(gateway, context, command)
    assert len(result.pages) == 2 and len(result.spreads) == 1
    with pymupdf.open(
        stream=store.read_blob(context.project_id, result.pdf_asset_id), filetype="pdf"
    ) as pdf:
        assert len(pdf) == 2
        assert "college" in " ".join(page.get_text() for page in pdf)
    assert (
        store.read_blob(context.project_id, result.original_text_asset_id).decode() == command.text
    )
    assert create_magazine(gateway, context, command) == result
    with pytest.raises(PermissionError):
        create_magazine(gateway, context, CreateMagazineCommand(text="Different source"))


def test_measured_copy_repair_uses_editor_and_independent_fact_check(
    store, context, pricing, provider_factory
):
    from editorial_studio.magazine.service import repair_copy

    source = EditorialSection(
        title="An unusually long afternoon together",
        deck="A college day",
        body="We stayed together at the park until sunset.",
    )
    revised = source.model_copy(update={"title": "Until sunset"})
    provider = provider_factory(
        [
            ProviderResult(visible_text=revised.model_dump_json()),
            ProviderResult(visible_text=EditorialCheck(accepted=True, issues=[]).model_dump_json()),
        ]
    )
    gateway = Gateway(store, provider, pricing)
    repaired = repair_copy(
        gateway,
        context,
        source,
        ["headline cannot fit 180 x 80 mm at minimum display size"],
        allow_model=True,
    )
    assert repaired.title == "Until sunset" and provider.calls == 2
    assert (
        repair_copy(
            gateway,
            context,
            source,
            ["headline cannot fit 180 x 80 mm at minimum display size"],
            allow_model=True,
        )
        == repaired
    )
    assert provider.calls == 2


def test_single_point_font_contour_is_not_a_drawable_closepath():
    from editorial_studio.canvas.typography.outlines import GeometryPen

    pen = GeometryPen(None, 1)
    pen._moveTo((1, 1))
    pen._closePath()
    assert pen.commands == []


def test_tiny_photo_magazine_uses_real_local_enhancement_and_proper_cover_order(
    store, context, pricing, provider_factory
):
    from editorial_studio.contracts.models import CriticVerdict
    from editorial_studio.creative.models import CriticAssessment

    plan = EditorialPlan(
        title="Until sunset",
        sections=[
            EditorialSection(
                title="Until sunset",
                deck="A day together",
                body="We stayed together in the park until sunset.",
                image_indices=[0],
            )
        ],
        rationale="A photographic memory with strong type",
    )
    review = CriticAssessment(
        verdict=CriticVerdict.ACCEPT, score=0.8, findings=[], rationale="Readable proof"
    )
    provider = provider_factory(
        [
            ProviderResult(visible_text=plan.model_dump_json()),
            ProviderResult(visible_text=EditorialCheck(accepted=True, issues=[]).model_dump_json()),
            ProviderResult(visible_text=review.model_dump_json()),
        ]
    )
    result = create_magazine(
        Gateway(store, provider, pricing),
        context,
        CreateMagazineCommand(
            text="We stayed together in the park until sunset.", photos=[image_input()]
        ),
    )
    assert result.visual_review.verdict == CriticVerdict.ACCEPT and provider.calls == 3
    assert result.pages[0].number == 1 and result.pages[0].side == "right"
    assert result.pages[-1].side == "left"
    assert store.list("prepared_image", PreparedImage, context.project_id)
    with pymupdf.open(
        stream=store.read_blob(context.project_id, result.pdf_asset_id), filetype="pdf"
    ) as pdf:
        assert "Until" in pdf[0].get_text()
        assert "stayed" in pdf[-1].get_text()


def test_installed_fonts_extend_mixed_script_copy_without_changing_it():
    from editorial_studio.canvas.typography.engine import TypographyEngine
    from editorial_studio.canvas.typography.fallbacks import with_font_coverage
    from editorial_studio.canvas.typography.fonts import FontRegistry
    from editorial_studio.contracts.models import BoundsMM, TextLayer

    text = "ஒரு இனிய நாள். एक अच्छा दिन. 一个好日子。"
    cfg = with_font_coverage(FontRegistry().config, text)
    engine = TypographyEngine(FontRegistry(configuration=cfg))
    report = engine.measure_text(
        TextLayer(
            id="mixed",
            name="Mixed source",
            semantic_role="body",
            z_index=0,
            text_content=text,
            style_name="body",
            bounds=BoundsMM(x_mm=0, y_mm=0, width_mm=180, height_mm=100),
        )
    )
    if not any(font.id.startswith("fallback-") for font in cfg.fonts):
        pytest.skip("System fonts for these scripts are not installed")
    assert not any(f.code == "UNSUPPORTED_SCRIPT" for f in report.findings)
    assert report.overflow_start_char is None


def test_long_story_gets_more_pages_without_losing_body_or_readability(store, context, pricing):
    from editorial_studio.canvas.models import CanvasDocument
    from editorial_studio.contracts.models import TextLayer
    from editorial_studio.creative.models import CompiledConcept

    source = "An afternoon together. " + (
        "We walked through the park and talked about our college memories. " * 30
    )
    result = create_magazine(
        Gateway(store, LocalOnlyProvider(), pricing), context, CreateMagazineCommand(text=source)
    )
    assert len(result.pages) > 4
    rendered = []
    for spread in result.spreads[1:]:
        concept = store.get("concept", spread.concept_id, CompiledConcept)
        body_ids = {
            t.node_id
            for t in concept.proposal.treatments
            if t.style_role == "body" and t.style_name
        }
        document = CanvasDocument.model_validate_json(
            store.read_blob(context.project_id, spread.document_asset_id)
        )
        rendered.extend(
            layer.text_content
            for layer in document.scene.layers
            if isinstance(layer, TextLayer) and layer.id in body_ids
        )
    assert "".join(rendered) == source
    assert sorted(p.number for p in result.pages) == list(range(1, len(result.pages) + 1))
    for page in result.pages:
        if page.number not in (1, len(result.pages)):
            assert page.side == ("left" if page.number % 2 == 0 else "right")
