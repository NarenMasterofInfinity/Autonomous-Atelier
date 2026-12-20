"""Bounded source assignment and geometry recovery for captured editorial programs."""

from functools import lru_cache
from io import BytesIO

from PIL import Image
from pydantic import Field

from editorial_studio.content.ledger import digest
from editorial_studio.contracts import models as m
from editorial_studio.creative.compiler import node_bounds
from editorial_studio.photos.models import PhotoAssessment
from editorial_studio.photos.preparation import prepare_image
from editorial_studio.reference_studio.fitting import fit_program, story_images
from editorial_studio.reference_studio.programs import face_visibility
from editorial_studio.segmentation.models import SegmentPrompt
from editorial_studio.telemetry.tools import tool_span


class FitEvidence(m.StrictModel):
    id: str
    project_id: str
    program_id: str
    story_id: str
    assignments: dict[str, int]
    changes: list[str] = Field(default_factory=list)
    failures: list[str] = Field(default_factory=list)
    source_ppi: dict[str, float] = Field(default_factory=dict)
    output_ppi: dict[str, float] = Field(default_factory=dict)


@lru_cache(maxsize=1)
def segmenter():
    from editorial_studio.segmentation.service import MobileSAMBackend

    return MobileSAMBackend()


def photo_assignments(store, project, story, program, variant=0):
    """Jointly assign linked photo/alpha slots, considering every supplied image."""
    photos = [store.get("photo", key, PhotoAssessment) for key in story.photo_assessment_ids]
    if any(p is None or p.project_id != project for p in photos):
        raise PermissionError("Program photo outside story project")
    slots = {}
    for slot in program.slots:
        if slot.role in ("photo", "alpha"):
            slots.setdefault(slot.photo_index, []).append(slot)
    if slots and not photos:
        raise ValueError("This photographic program needs a photograph; use a typographic family")
    nodes = {n.id: n for n in program.proposal.graph.nodes}
    treatments = {t.node_id: t for t in program.proposal.treatments}
    used, assignment = set(), {}
    for original, group in sorted(slots.items(), key=lambda item: -len(item[1])):
        ranked = []
        for index, photo in enumerate(photos):
            score = 0
            for slot in group:
                frame = node_bounds(nodes[slot.node_id], treatments[slot.node_id])
                aspect = photo.width_px / photo.height_px
                target = frame.width_mm / frame.height_mm
                retained = min(aspect / target, target / aspect)
                ppi = min(photo.width_px / frame.width_mm, photo.height_px / frame.height_mm) * 25.4
                visibility = min(
                    (face_visibility(f, aspect, target) for f in photo.faces), default=1
                )
                score += retained * 3 + min(ppi / 250, 1) + visibility * 4
                if slot.role == "alpha":
                    score += 1 if len(photo.faces) == 1 else -0.2 * len(photo.faces)
            score -= 2 if index in used and len(used) < len(photos) else 0
            ranked.append((score, -index, index))
        ranked.sort(reverse=True)
        selected = ranked[min(variant if original == min(slots) else 0, len(ranked) - 1)][2]
        assignment[original] = selected
        used.add(selected)
    return assignment


def ensure_alpha(store, context, story, index):
    images = story_images(store, context.project_id, story, index)
    if images["alpha"]:
        return
    from editorial_studio.segmentation.service import segment

    photo = store.get("photo", story.photo_assessment_ids[index], PhotoAssessment)
    faces = photo.faces
    if faces:
        x = max(0, min(f.x for f in faces) - 0.15)
        y = max(0, min(f.y for f in faces) - 0.12)
        right = min(1, max(f.x + f.width for f in faces) + 0.15)
        bottom = min(1, max(f.y + f.height for f in faces) + 0.45)
        box = m.NormalizedRegion(x=x, y=y, width=right - x, height=bottom - y)
    else:
        box = m.NormalizedRegion(x=0.03, y=0.03, width=0.94, height=0.94)
    segment(
        store,
        context,
        SegmentPrompt(source_asset_id=photo.source_asset_id, box=box),
        backend=segmenter(),
    )


def rebalance_display(program):
    """Let a new headline occupy the reference's complete display territory."""
    slots = [s for s in program.slots if s.role == "headline"]
    if len(slots) < 2 or program.photo_fill_groups:
        return
    nodes = {n.id: n for n in program.proposal.graph.nodes}
    treatments = {t.node_id: t for t in program.proposal.treatments}
    styles = {s.name: s for s in program.proposal.typography.styles}
    primary = max(slots, key=lambda s: styles[treatments[s.node_id].style_name].font_size_pt)
    regions = [nodes[s.node_id].target_region for s in slots]
    left, top = min(r.x for r in regions), min(r.y for r in regions)
    right, bottom = max(r.x + r.width for r in regions), max(r.y + r.height for r in regions)
    nodes[primary.node_id].target_region = m.NormalizedRegion(
        x=left, y=top, width=right - left, height=bottom - top
    )
    primary.source_fraction = 1
    primary.source_order = 0
    primary.display_line_count = None
    primary.display_ink_overhang_mm = None
    removed = {s.node_id for s in slots if s != primary}
    # Decorations depending on a removed glyph mask must also disappear.
    for relation in program.proposal.graph.relationships:
        if relation.relation == "clips_to" and relation.target_id in removed:
            removed.add(relation.source_id)
    program.slots = [s for s in program.slots if s.node_id not in removed]
    program.proposal.graph.nodes = [n for n in program.proposal.graph.nodes if n.id not in removed]
    program.proposal.treatments = [
        t for t in program.proposal.treatments if t.node_id not in removed
    ]
    program.proposal.graph.relationships = [
        r for r in program.proposal.graph.relationships if not {r.source_id, r.target_id} & removed
    ]


def fit_adaptive(store, context, story, program, *, minimum_body_pt=11):
    """Measure up to three assignments/variants before reporting a recoverable fit failure."""
    evidence = FitEvidence(
        id=digest(f"{context.run_id}:{program.id}:adaptive-v1"),
        project_id=context.project_id,
        program_id=program.id,
        story_id=story.id,
        assignments={},
    )
    for variant in range(3):
        trial = program.model_copy(deep=True)
        if variant:
            rebalance_display(trial)
        assignment = photo_assignments(store, context.project_id, story, trial, max(0, variant - 1))
        evidence.assignments = {str(k): v for k, v in assignment.items()}
        nodes = {n.id: n for n in trial.proposal.graph.nodes}
        treatments = {t.node_id: t for t in trial.proposal.treatments}
        assets = {}
        try:
            for slot in trial.slots:
                if slot.role == "headline" and variant:
                    slot.display_line_count = None
                    evidence.changes.append(
                        "Rebalanced headline line breaks at the reference's display scale"
                    )
                if slot.role not in ("photo", "alpha"):
                    continue
                index = assignment[slot.photo_index]
                if slot.role == "alpha":
                    ensure_alpha(store, context, story, index)
                images = story_images(store, context.project_id, story, index)
                asset_id = images[slot.role]
                if asset_id is None:
                    raise ValueError(
                        "Automatic cutout did not pass edge checks; use an intact-photo family"
                    )
                image = Image.open(BytesIO(store.read_blob(context.project_id, asset_id)))
                node = nodes[slot.node_id]
                treatment = treatments[node.id]
                frame = node_bounds(node, treatment)
                if variant and not any(node.id in group for group in trial.photo_fill_groups):
                    # Preserve the entire subject inside its allotted visual area.
                    r = node.target_region
                    factor = min(r.width * 420 / image.width, r.height * 297 / image.height)
                    w, h = image.width * factor / 420, image.height * factor / 297
                    node.target_region = m.NormalizedRegion(
                        x=max(0, r.x + (r.width - w) / 2),
                        y=max(0, r.y + (r.height - h) / 2),
                        width=w,
                        height=h,
                    )
                    treatment.image_bleed_mm = 0
                    slot.reference_crop_fraction = None
                    frame = node_bounds(node, treatment)
                    evidence.changes.append(
                        f"Preserved full photograph in {node.id} rather than cropping its subjects"
                    )
                ppi = min(image.width / frame.width_mm, image.height / frame.height_mm) * 25.4
                evidence.source_ppi[node.id] = ppi
                if ppi < 150 and asset_id not in assets:
                    scale = 2 if ppi >= 75 else 4
                    prepared = None
                    try:
                        prepared = prepare_image(store, context, asset_id, scale=scale)
                    except (FileNotFoundError, ImportError, RuntimeError, ValueError) as error:
                        evidence.changes.append(
                            f"Enhancement unavailable for {node.id}; original source retained: {error}"
                        )
                    if prepared is not None and prepared.usable:
                        assets[asset_id] = prepared.output_asset_id
                        evidence.changes.append(
                            f"Enhanced {node.id} with {prepared.backend} x{scale}; original {ppi:.0f} PPI retained in evidence"
                        )
                output_ppi = ppi
                if asset_id in assets:
                    out = Image.open(BytesIO(store.read_blob(context.project_id, assets[asset_id])))
                    output_ppi *= out.width / image.width
                evidence.output_ppi[node.id] = output_ppi
                if output_ppi < 150:
                    treatment.image_treatment = "grain"
                    evidence.changes.append(
                        f"Used a deliberate grain treatment for {node.id}; source detail remains limited"
                    )
            with tool_span(store, context, "adapt_reference_assignment_and_geometry") as tool:
                proposal, ratio = fit_program(
                    store,
                    context.project_id,
                    story,
                    trial,
                    minimum_body_pt=minimum_body_pt,
                    image_assignment=assignment,
                    image_assets=assets,
                )
                store.put_records(("fit_evidence", evidence.id, context.project_id, evidence))
                tool.output_asset_ids.append(store.json_blob(context.project_id, evidence).id)
                return proposal, ratio
        except (ValueError, ImportError, FileNotFoundError, RuntimeError) as error:
            evidence.failures.append(f"Variant {variant + 1}: {error}")
    store.put_records(("fit_evidence", evidence.id, context.project_id, evidence))
    raise ValueError("; ".join(evidence.failures))
