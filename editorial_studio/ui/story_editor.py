"""A persistent, source-preserving story draft with local image previews."""

import hashlib
from uuid import uuid4

import streamlit as st
import yaml

from editorial_studio.core.jobs import Command, IngestStoryCommand, Queue
from editorial_studio.settings import ROOT
from editorial_studio.ui.intake import import_body, inspect_uploads, story_from_draft


def prefix(project):
    return f"intake:{project}:"


def reset_draft(project):
    base = prefix(project)
    generation = st.session_state.get(base + "generation", 0) + 1
    for key in list(st.session_state):
        if key.startswith(base):
            del st.session_state[key]
    st.session_state[base + "generation"] = generation


def receive_images(project, key):
    images, errors = inspect_uploads([(f.name, f.getvalue()) for f in st.session_state[key] or []])
    st.session_state[prefix(project) + "images"] = images
    st.session_state[prefix(project) + "image_errors"] = errors


def receive_text(project, key):
    base = prefix(project)
    upload = st.session_state[key]
    if upload is None:
        st.session_state.pop(base + "text_error", None)
        return
    try:
        st.session_state[base + "body"] = import_body(upload.getvalue())
        st.session_state.pop(base + "text_error", None)
    except ValueError as error:
        st.session_state[base + "text_error"] = str(error)


def load_sample(project):
    cfg = yaml.safe_load((ROOT / "config/flagship.yaml").read_text())
    source = next(row for row in cfg["asset_sources"] if row["filename"] == "collins-original.jpg")
    path = ROOT / "data/flagship" / source["filename"]
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]:
        st.session_state[prefix(project) + "sample_error"] = (
            "The local sample photograph is unavailable or differs from its pinned source. You can upload your own images."
        )
        return
    reset_draft(project)
    base = prefix(project)
    for key in ("title", "deck", "author"):
        st.session_state[base + key] = cfg["story"][key]
    st.session_state[base + "body"] = "\n\n".join(cfg["story"]["paragraphs"])
    st.session_state[base + "source"] = source["url"]
    st.session_state[base + "credit"] = source["credit"]
    images, errors = inspect_uploads([(source["filename"], path.read_bytes())])
    st.session_state[base + "images"] = images
    st.session_state[base + "image_errors"] = errors
    st.session_state[base + "sample"] = True


def workflow_inputs(store, project):
    base = prefix(project)
    defaults = {
        "id": "story-" + uuid4().hex[:8],
        "title": "",
        "deck": "",
        "body": "",
        "author": "",
        "source": "User upload",
        "credit": "",
        "images": [],
        "image_errors": [],
        "generation": 0,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(base + key, value)
    with st.expander("Add a story", expanded=True):
        st.caption(
            "Paste one article and add its supporting images. For a magazine, add six articles separately so each keeps its own pictures and credits."
        )
        buttons = st.columns([1, 1, 3])
        buttons[0].button("Use a sample story", on_click=load_sample, args=(project,))
        buttons[1].button(
            "Start another story",
            on_click=reset_draft,
            args=(project,),
            help="Clear this draft. Saved stories remain available.",
        )
        if st.session_state.get(base + "sample_error"):
            st.info(st.session_state[base + "sample_error"])
        if st.session_state.get(base + "sample"):
            st.caption(
                "Sample: original studio essay with a public NASA photograph. Loading it makes no model call."
            )
        left, right = st.columns([3, 2])
        left.text_input("Story title", key=base + "title", placeholder="Give this article a title")
        right.text_input("Author / byline", key=base + "author")
        st.text_area(
            "Short introduction",
            key=base + "deck",
            height=90,
            help="A short introduction, standfirst or subtitle.",
        )
        text_key = f"upload:{project}:text:{st.session_state[base + 'generation']}"
        st.file_uploader(
            "Import body text (.txt or .md)",
            type=["txt", "md"],
            max_upload_size=2,
            key=text_key,
            on_change=receive_text,
            args=(project, text_key),
            help="UTF-8, up to 2 MB. The complete text becomes the body; it is not automatically split into articles.",
        )
        st.text_area(
            "Story body",
            key=base + "body",
            height=280,
            placeholder="Paste the complete article here. Paragraph breaks are preserved.",
        )
        if st.session_state.get(base + "text_error"):
            st.error(st.session_state[base + "text_error"])
        image_key = f"upload:{project}:images:{st.session_state[base + 'generation']}"
        st.file_uploader(
            "Supporting images",
            type=["png", "jpg", "jpeg", "webp"],
            accept_multiple_files=True,
            max_upload_size=25,
            key=image_key,
            on_change=receive_images,
            args=(project, image_key),
            help="Up to 20 images, 25 MB per image and 100 MB total. Add or remove files in the uploader; the current image set is previewed below. Upload order is preserved.",
        )
        images = st.session_state[base + "images"]
        for error in st.session_state[base + "image_errors"]:
            st.error(error)
        columns = st.columns(2)
        columns[0].text_input(
            "Photo source",
            key=base + "source",
            help="The source used for all images, unless overridden below.",
        )
        columns[1].text_input(
            "Photo credit",
            key=base + "credit",
            help="Photographer or image credit. Each image can have a different credit below.",
        )
        credits = {}
        if images:
            st.caption(
                f"{len(images)} supporting image(s) · {len(st.session_state[base + 'body'].split())} body words · exact text and image order are kept"
            )
            gallery = st.columns(3)
            for index, image in enumerate(images):
                with gallery[index % 3]:
                    st.image(image.thumbnail, width="stretch")
                    st.caption(f"{index + 1}. {image.name} · {image.width:,} × {image.height:,} px")
                    with st.expander(f"Credits for image {index + 1}"):
                        custom = st.checkbox(
                            "Use separate image credits", key=base + image.digest + ":custom"
                        )
                        if custom:
                            source = st.text_input(
                                "Image source",
                                value=st.session_state[base + "source"],
                                key=base + image.digest + ":source",
                            )
                            credit = st.text_input(
                                "Image credit",
                                value=st.session_state[base + "credit"],
                                key=base + image.digest + ":credit",
                            )
                        else:
                            source, credit = (
                                st.session_state[base + "source"],
                                st.session_state[base + "credit"],
                            )
                            st.caption(source + " · " + (credit or "Add a photo credit above"))
                    credits[image.digest] = (source, credit)
        if st.button("Save story and analyse images", type="primary"):
            try:
                if st.session_state[base + "image_errors"] or st.session_state.get(
                    base + "text_error"
                ):
                    raise ValueError("Fix the upload errors before saving this story.")
                story = story_from_draft(
                    {
                        key: st.session_state[base + key]
                        for key in ("id", "title", "deck", "body", "author")
                    },
                    images,
                    credits,
                )
                key = (
                    "intake-"
                    + hashlib.sha256(
                        (project + "\0" + story.model_dump_json()).encode()
                    ).hexdigest()
                )
                created = Queue(store).submit_once(
                    Command(id=key, project_id=project, payload=IngestStoryCommand(story=story))
                )
                st.session_state[base + "receipt"] = key
                st.success(
                    "Story preparation queued. Follow its progress in Workspace activity."
                    if created
                    else "This exact story has already been submitted. Its current state is shown in Workspace activity."
                )
            except ValueError as error:
                st.error(str(error))
        st.caption(
            "Saving prepares your source text and images locally. It does not call an AI model. Your draft stays available when you change tabs or projects."
        )
