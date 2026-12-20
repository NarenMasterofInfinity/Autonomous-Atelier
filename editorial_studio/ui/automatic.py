"""Story-only creation and direct results for the automatic magazine workflow."""

import base64
import hashlib

import streamlit as st

from editorial_studio.core.jobs import Command, CreateMagazineCommand, Queue
from editorial_studio.magazine.models import AutomaticMagazine, EditorialRevision
from editorial_studio.photos.models import PhotoInput
from editorial_studio.ui.intake import import_body, inspect_uploads


def receive_photos(project, key):
    images, errors = inspect_uploads([(f.name, f.getvalue()) for f in st.session_state[key] or []])
    st.session_state["automatic:" + project + ":images"] = images
    st.session_state["automatic:" + project + ":image_errors"] = errors


def automatic_inputs(store, project):
    base = "automatic:" + project + ":"
    st.subheader("Create your magazine")
    st.caption(
        "Add your story and any photographs. The studio chooses the editorial direction, edits the copy, prepares images and designs the pages."
    )
    st.session_state.setdefault(base + "text", "")
    imported = st.file_uploader(
        "Import story (.txt or .md)",
        type=["txt", "md"],
        key="upload:" + base + "import",
        max_upload_size=2,
    )
    if imported is not None:
        digest = hashlib.sha256(imported.getvalue()).hexdigest()
        if st.session_state.get(base + "imported") != digest:
            try:
                st.session_state[base + "text"] = import_body(imported.getvalue())
                st.session_state[base + "imported"] = digest
            except ValueError as error:
                st.error(str(error))
    text = st.text_area(
        "Your story",
        key=base + "text",
        height=300,
        placeholder="Paste everything you want the magazine to tell. Titles and page copy are prepared automatically.",
    )
    photo_key = "upload:" + base + "photos"
    st.file_uploader(
        "Photos (optional)",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
        max_upload_size=25,
        key=photo_key,
        on_change=receive_photos,
        args=(project, photo_key),
    )
    images = st.session_state.get(base + "images", [])
    errors = st.session_state.get(base + "image_errors", [])
    if images:
        columns = st.columns(min(5, len(images)))
        for i, image in enumerate(images):
            columns[i % len(columns)].image(image.thumbnail, width="stretch", caption=image.name)
    for error in errors:
        st.caption("Skipped image: " + error)
    st.caption(
        "The model may paraphrase your story. Originals are retained. Creation uses the configured AI provider; image enhancement and cutouts run locally."
    )
    if st.button("Create magazine", type="primary", key="action:" + base + "create"):
        if not text.strip():
            st.error("Add your story to create a magazine.")
            return
        payload = CreateMagazineCommand(
            text=text,
            photos=[
                PhotoInput(
                    filename=i.name,
                    data_base64=base64.b64encode(i.raw).decode(),
                    source_uri="User upload",
                )
                for i in images
            ],
        )
        key = (
            "magazine-"
            + hashlib.sha256((project + "\0" + payload.model_dump_json()).encode()).hexdigest()[:32]
        )
        created = Queue(store).submit_once(Command(id=key, project_id=project, payload=payload))
        st.success(
            "Magazine creation queued. Follow its progress in the sidebar."
            if created
            else "This material has already been submitted. Its status is in Workspace activity."
        )


def render_automatic(store, project, *, download_only=False):
    rows = store.list("automatic_magazine", AutomaticMagazine, project)
    if not rows:
        return False
    chosen = st.selectbox(
        "Automatic magazine",
        [r.id for r in reversed(rows)],
        format_func=lambda key: next(r.title for r in rows if r.id == key),
    )
    result = next(r for r in rows if r.id == chosen)
    st.write("**" + result.title + "**")
    st.caption(
        f"{len(result.pages)} pages · {len(result.spreads)} spreads · "
        + result.state.replace("_", " ")
    )
    st.download_button(
        "Download magazine PDF",
        store.read_blob(project, result.pdf_asset_id),
        file_name=result.id + ".pdf",
        mime="application/pdf",
        key="auto-pdf-" + result.id,
        on_click="ignore",
    )
    if not download_only:
        if result.findings:
            st.info(
                "This proof has processing or review findings. Open Editorial decisions below for details."
            )
        if st.button("Create another version", key="another-magazine-" + result.id):
            from uuid import uuid4

            payload = CreateMagazineCommand(
                text=store.read_blob(project, result.original_text_asset_id).decode(),
                photos=[
                    PhotoInput(
                        filename=f"photo-{i}.png",
                        data_base64=base64.b64encode(store.read_blob(project, key)).decode(),
                        source_uri="User upload",
                    )
                    for i, key in enumerate(result.original_photo_asset_ids)
                ],
            )
            Queue(store).submit(
                Command(id="magazine-" + uuid4().hex, project_id=project, payload=payload)
            )
            st.success("A new version is queued. Earlier versions remain available.")
        view = st.radio(
            "Magazine view",
            ["Facing pages", "Single page", "Overview"],
            horizontal=True,
            key="auto-view-" + result.id,
        )
        if view == "Overview":
            st.image(store.read_blob(project, result.contact_sheet_asset_id), width="stretch")
        elif view == "Facing pages":
            index = st.selectbox(
                "Spread",
                list(range(len(result.spreads))),
                format_func=lambda i: (
                    f"Back cover {len(result.pages)} / Front cover 1"
                    if i == 0
                    else f"Pages {2 * i} / {2 * i + 1}"
                ),
                key="auto-spread-" + result.id,
            )
            st.image(store.read_blob(project, result.spreads[index].png_asset_id), width="stretch")
        else:
            from io import BytesIO

            from PIL import Image

            number = st.select_slider(
                "Page", options=[p.number for p in result.pages], key="auto-page-" + result.id
            )
            page = next(p for p in result.pages if p.number == number)
            image = Image.open(
                BytesIO(store.read_blob(project, result.spreads[page.spread_index].png_asset_id))
            )
            half = image.width // 2
            st.image(
                image.crop(
                    (
                        0 if page.side == "left" else half,
                        0,
                        half if page.side == "left" else image.width,
                        image.height,
                    )
                ),
                width="stretch",
            )
        with st.expander("Editorial decisions and source material"):
            st.download_button(
                "Download original story",
                store.read_blob(project, result.original_text_asset_id),
                file_name="original-story.txt",
                on_click="ignore",
            )
            for key in result.revision_ids:
                revision = store.get("editorial_revision", key, EditorialRevision)
                st.write(revision.plan.rationale)
                st.caption(
                    "Model edited; source comparison passed"
                    if revision.model_edited
                    else "Original source retained for local composition"
                )
                st.json(revision.plan.model_dump(mode="json"))
            for finding in result.findings:
                st.caption(finding)
    return True
