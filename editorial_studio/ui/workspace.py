"""Readable project readiness and live activity, without provider calls or heavy payloads."""

import fcntl
import json

import streamlit as st

from editorial_studio.art_direction.models import ProvisionalIdentity
from editorial_studio.content.ledger import ProvenanceLedger
from editorial_studio.core.jobs import Queue
from editorial_studio.creative.issue_models import IssueResult
from editorial_studio.creative.models import CreativeSpread
from editorial_studio.photos.models import IngestedStory
from editorial_studio.reference_studio.models import ReferenceComposition

TASKS = {
    "create_magazine": "Create magazine automatically",
    "ingest_story": "Prepare story and images",
    "build_identity": "Build publication style",
    "build_reference_composition": "Fit editorial references",
    "build_creative_spread": "Design a creative spread",
    "build_tournament": "Compare six design directions",
    "build_issue": "Compose a magazine",
    "revise_issue": "Revise magazine pages",
    "segment_subject": "Create a subject cutout",
    "patch_scene": "Apply a canvas edit",
    "rollback_scene": "Restore a saved version",
    "export_production": "Check production PDF",
    "create_proof": "Render a local proof",
    "model_call": "Provider check",
    "reconcile": "Recover a model response",
    "build_capability_proofs": "Build technique proofs",
    "package_final_identity": "Assemble style proofs",
    "review_identity": "Record style review",
    "review_final_identity": "Record final style review",
}


def processor_active(store):
    path = store.root / ".worker.lock"
    if not path.exists():
        return False
    try:
        with path.open("r") as stream:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            fcntl.flock(stream, fcntl.LOCK_UN)
        return False
    except OSError:
        return None


def open_tab(name):
    st.session_state["next_workspace_tab"] = name
    st.rerun(scope="app")


def readiness(store, project):
    from editorial_studio.magazine.models import AutomaticMagazine

    stories = store.list("story", IngestedStory, project)
    identities = store.list("identity", ProvisionalIdentity, project)
    compositions = store.list("reference_composition", ReferenceComposition, project)
    spreads = store.list("creative_spread", CreativeSpread, project)
    issues = store.list("issue", IssueResult, project)
    automatic = store.list("automatic_magazine", AutomaticMagazine, project)
    columns = st.columns(4)
    for column, title, value in zip(
        columns,
        ("Stories", "Supporting images", "Designed spreads", "Magazines"),
        (
            len(stories),
            len({key for s in stories for key in s.photo_assessment_ids}),
            len(spreads),
            len(issues) + len(automatic),
        ),
        strict=True,
    ):
        column.metric(title, value)
    if not stories:
        st.info(
            "Paste your story and optionally add photographs below. Create magazine prepares the editorial direction and pages automatically."
        )
    elif not identities:
        st.info(
            "Your material is ready. Use Create magazine for automatic design, or open Design for manual controls."
        )
    elif not compositions and not spreads:
        st.info("Text, images and a publication style are ready. Choose a design workflow below.")
    else:
        st.caption(
            "Add another article or create a new design. Your saved work is available in Spread Studio and Export."
        )


def live_activity(store, project):
    @st.fragment(run_every="2s")
    def panel():
        st.subheader("Workspace activity")
        active = processor_active(store)
        if active is False:
            st.warning(
                "The background processor is stopped. You can prepare a draft; queued jobs will run after the worker starts."
            )
            with st.expander("Start the background worker"):
                st.code("python -m editorial_studio.worker", language="bash")
                st.caption(
                    "Run this from the repository root in the same environment as the app. Keep that terminal open."
                )
        elif active:
            st.caption(
                "Background processor active · a worker or local batch holds this workspace's execution lock"
            )
        jobs = Queue(store).activity(project, limit=8)
        with st.expander(
            "Recent tasks",
            expanded=any(
                j.status in {"queued", "running", "failed", "needs_reconciliation"} for j in jobs
            ),
        ):
            if not jobs:
                st.caption("No jobs in this project yet.")
            else:
                for job in jobs[:5]:
                    left, right = st.columns([4, 1])
                    left.write(TASKS.get(job.kind, job.kind.replace("_", " ")))
                    right.caption(job.status.replace("_", " ").title())
                    if job.label:
                        story = store.get("story", job.label, IngestedStory)
                        label = (
                            ProvenanceLedger(store, project).get(story.title_block_id).source_text
                            if story and story.project_id == project
                            else job.label
                        )
                        st.caption(label)
                    if job.status == "running":
                        if job.kind == "create_magazine":
                            from editorial_studio.magazine.models import MagazineProgress

                            progress = store.get("magazine_progress", job.id, MagazineProgress)
                            if progress:
                                st.caption(progress.phase + " · " + progress.detail)
                        with store.connection() as db:
                            row = db.execute(
                                "SELECT kind,payload FROM records WHERE project_id=? AND kind IN ('tool','call') AND (json_extract(payload,'$.run_id')=? OR substr(json_extract(payload,'$.run_id'),1,?)=?) ORDER BY updated_at DESC LIMIT 1",
                                (project, job.id, len(job.id) + 1, job.id + "-"),
                            ).fetchone()
                        if row:
                            data = json.loads(row[1])
                            step = (
                                data.get("tool_name")
                                if row[0] == "tool"
                                else data.get("agent_name")
                            )
                            phase = (
                                "Latest step: "
                                if data.get("status") == "completed"
                                else "Current step: "
                            )
                            st.caption(phase + (step or "Preparing output").replace("_", " "))
                    elif job.status == "failed":
                        st.error(job.error or "This job failed. Open detailed logs to inspect it.")
                        if job.kind == "ingest_story" and st.button(
                            "Retry story preparation", key="retry-intake-" + job.id
                        ):
                            Queue(store).retry_ingestion(job.id, project)
                            st.rerun()
                    elif job.status == "needs_reconciliation":
                        st.warning(
                            "The provider outcome needs recovery. Inspect this call in detailed logs before submitting it again."
                        )
        left, right = st.columns(2)
        if left.button("Refresh workspace", key="refresh-workspace"):
            st.rerun(scope="app")
        if right.button("Open detailed logs", key="open-workspace-logs"):
            open_tab("Logs & Telemetry")
        st.caption(
            "Activity refreshes automatically. Refresh the workspace after a job completes to make new material available in the forms."
        )

    panel()
