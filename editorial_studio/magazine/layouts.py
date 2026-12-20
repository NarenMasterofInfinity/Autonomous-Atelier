"""Measured alternate composition families for material unsuited to captured references."""

from io import BytesIO

from PIL import Image

from editorial_studio.canvas.typography.fonts import TypeStyle
from editorial_studio.contracts import models as m
from editorial_studio.creative.compiler import story_sources
from editorial_studio.creative.models import ConceptProposal, ConceptTypography, NodeTreatment
from editorial_studio.design_system.models import PairingCatalog
from editorial_studio.design_system.system import DesignSystem
from editorial_studio.photos.models import PhotoAssessment
from editorial_studio.reference_studio.models import (
    CompositionProgram,
    CompositionSlot,
    LayoutCharacteristics,
)
from editorial_studio.spatial.skills import rect


def responsive_program(store, project, story, identity, *, variant=0, cover=False):
    """A photographic feature, documentary sequence or typography-led literary spread."""
    system = DesignSystem(
        tokens=identity.tokens,
        pairing_catalog=PairingCatalog(pairings=[identity.pairing]),
        font_configuration=identity.typography,
    )
    fonts = system.typography(identity.bible).fonts
    paper, ink, accent = "#f0ebdf", "#22211f", identity.guidelines.palette_roles["accent"]
    if variant == 2:
        paper, ink, accent = "#162d3b", "#f4efdf", "#efbc49"
    nodes, treatments, slots, styles = [], [], [], []
    sources = dict(story_sources(store, project, story))

    def region(box):
        x, y, w, h = box
        return m.NormalizedRegion(x=x / 420, y=y / 297, width=w / 420, height=h / 297)

    def vector(key, box, color, z):
        nodes.append(
            m.ConceptNode(id=key, role="vector", target_region=region(box), z_order_hint=z)
        )
        treatments.append(NodeTreatment(node_id=key, path=rect(*box), fill_color=color))

    def text(key, role, box, size, *, color=ink, font=None, fraction=1, order=0):
        name = "automatic." + key
        styles.append(
            TypeStyle(
                name=name,
                font_id=font or identity.pairing.body_font_id,
                font_size_pt=size,
                color=color,
                line_spacing=1.1 if role == "headline" else 1.25,
                min_paragraph_lines=1 if role != "body" else 2,
            )
        )
        nodes.append(
            m.ConceptNode(
                id=key,
                role="text",
                derived_text_id=sources[role].id,
                target_region=region(box),
                z_order_hint=5,
            )
        )
        treatments.append(NodeTreatment(node_id=key, style_role=role, style_name=name))
        slots.append(
            CompositionSlot(node_id=key, role=role, source_order=order, source_fraction=fraction)
        )

    photos = [store.get("photo", key, PhotoAssessment) for key in story.photo_assessment_ids]
    if any(p is None or p.project_id != project for p in photos):
        raise PermissionError("Responsive photo outside story project")

    def photo(key, index, area):
        source = photos[index]
        image = Image.open(BytesIO(store.read_blob(project, source.source_asset_id)))
        x, y, w, h = area
        factor = min(w / image.width, h / image.height)
        box = (
            x + (w - image.width * factor) / 2,
            y + (h - image.height * factor) / 2,
            image.width * factor,
            image.height * factor,
        )
        nodes.append(
            m.ConceptNode(
                id=key,
                role="image",
                source_asset_id=source.source_asset_id,
                target_region=region(box),
                z_order_hint=1,
            )
        )
        treatments.append(NodeTreatment(node_id=key))
        slots.append(
            CompositionSlot(
                node_id=key, role="photo", photo_index=index, minimum_face_visibility=0.99
            )
        )

    vector("top-rule", (16, 12, 388, 1.2), accent, 4)
    if photos and variant == 2:
        count = min(4, len(photos))
        for i in range(count):
            x = (i % 2) * 210
            y = 0 if i < 2 else 167
            area = (x, y, 210, 130)
            if count == 1:
                area = (0, 0, 420, 255)
            photo(f"essay-{i}", i, area)
        vector("editorial-band", (0, 125, 420, 43), paper, 3)
        vector("caption-band", (0, 262, 420, 35), paper, 3)
        text(
            "title",
            "headline",
            (16, 128, 388, 37),
            72,
            color=ink,
            font=identity.pairing.headline_font_id,
        )
        text("deck", "deck", (16, 267, 184, 25), 15, color=accent)
        text(
            "body-0",
            "body",
            (228, 267, 174, 25),
            max(11, identity.tokens.minimum_body_pt),
            color=ink,
        )
        family = "immersive-photo-essay"
    elif photos and variant % 2 == 0:
        # A large photographic plane with a monumental title beneath it and a
        # dedicated reading page; the photograph keeps its complete subjects.
        photo("lead-photo", 0, (0, 18, 210, 180))
        text("title", "headline", (16, 203, 184, 80), 104, font=identity.pairing.headline_font_id)
        text(
            "deck",
            "deck",
            (228, 23, 174, 46),
            19,
            color=accent,
            font=identity.pairing.detail_font_id,
        )
        for i, x in enumerate((228, 318)):
            text(
                f"body-{i}",
                "body",
                (x, 80, 84, 199),
                max(11, identity.tokens.minimum_body_pt),
                fraction=0.5,
                order=i,
            )
        for i in range(1, min(3, len(photos))):
            photo(f"support-{i}", i, (228 + (i - 1) * 90, 210, 84, 68))
        # Reserve a clean band for supporting images rather than covering copy.
        if len(photos) > 1:
            for n in nodes:
                if n.id.startswith("body-"):
                    n.target_region.height = 120 / 297
        family = "documentary-feature"
    elif photos:
        # Photo sequence across the upper field; the lower half carries a
        # coherent display/reading rhythm on both sides of the fold.
        count = min(3, len(photos))
        for i in range(count):
            photo(f"sequence-{i}", i, (16 + i * 388 / count, 20, 388 / count - 5, 125))
        text("title", "headline", (16, 155, 184, 100), 100, font=identity.pairing.headline_font_id)
        text("deck", "deck", (228, 155, 174, 35), 17, color=accent)
        for i, x in enumerate((228, 318)):
            text(
                f"body-{i}",
                "body",
                (x, 196, 84, 86),
                max(11, identity.tokens.minimum_body_pt),
                fraction=0.5,
                order=i,
            )
        family = "photographic-sequence"
    else:
        vector("display-field", (0, 0, 210, 297), "#242a32", 0)
        vector("accent-block", (16, 260, 36, 16), accent, 1)
        text(
            "title",
            "headline",
            (16, 28, 184, 180),
            110,
            color="#f0ebdf",
            font=identity.pairing.headline_font_id,
        )
        text("deck", "deck", (228, 25, 174, 46), 20, color=accent)
        for i, x in enumerate((228, 318)):
            text(
                f"body-{i}",
                "body",
                (x, 82, 84, 196),
                max(11, identity.tokens.minimum_body_pt),
                fraction=0.5,
                order=i,
            )
        family = "typographic-feature"
    if cover:
        from editorial_studio.canvas.geometry import transform_path
        from editorial_studio.canvas.models import AffineMM

        by_id = {t.node_id: t for t in treatments}
        for node in nodes:
            r = node.target_region
            if r.width > 0.5:
                continue
            shift = 0.5 if r.x < 0.5 else -0.5
            node.target_region = r.model_copy(update={"x": r.x + shift})
            if by_id[node.id].path:
                by_id[node.id].path = transform_path(
                    by_id[node.id].path, AffineMM(e_mm=shift * 420)
                )
    proposal = ConceptProposal(
        visual_metaphor=family,
        compositional_structure="Display and reading areas balance across the facing pages",
        photography_treatment="Retain full subjects; prepare source detail for the actual placement",
        narrative_expression="Source-bound editorial text in a measured responsive composition",
        graph=m.SpatialConceptGraph(nodes=nodes, relationships=[]),
        treatments=treatments,
        typography=ConceptTypography.from_configuration(
            type(system.fonts.config)(fonts=fonts, styles=styles)
        ),
        spatial_intent=m.SpatialIntent(mode="guided"),
    )
    return CompositionProgram(
        id=f"responsive-{family}-v1",
        reference_id="responsive",
        source_project=project,
        family_id=family,
        name=family,
        proposal=proposal,
        slots=slots,
        minimum_display_ratio=0.40,
        characteristics=LayoutCharacteristics(
            background_color=paper,
            display_sizes_pt=[100],
            display_fonts=[identity.pairing.headline_font_id],
            paint_modes=["fill"],
            rotations_deg=[0],
            photographic_area_fraction=0.4 if photos else 0,
            mechanisms=[family],
            layer_order=[n.id for n in nodes],
            reading_regions=[],
        ),
    )
