"""A focused demo workspace; computation remains in the durable background worker."""

import streamlit as st

from editorial_studio.art_direction.models import ProvisionalIdentity
from editorial_studio.core.jobs import Command, ModelCommand, Queue, ReconcileCommand
from editorial_studio.core.storage import Store, identifier
from editorial_studio.creative.issue_models import IssueResult
from editorial_studio.creative.models import CreativeSpread
from editorial_studio.creative.tournament_models import TournamentResult
from editorial_studio.llm.contracts import ImageRequest, TextRequest
from editorial_studio.photos.models import IngestedStory
from editorial_studio.reference_studio.catalog import references
from editorial_studio.reference_studio.models import ReferenceComposition
from editorial_studio.settings import load_settings
from editorial_studio.ui.automatic import automatic_inputs, render_automatic
from editorial_studio.ui.creative import creative_inputs, render_creative
from editorial_studio.ui.identity import identity_inputs, render_identity
from editorial_studio.ui.issue import issue_exports, issue_inputs, render_issues
from editorial_studio.ui.production import production_exports
from editorial_studio.ui.reference_atlas import reference_exports, render_reference_atlas
from editorial_studio.ui.reference_composition import (
    reference_composition_exports,
    reference_composition_inputs,
    render_reference_compositions,
)
from editorial_studio.ui.studio import render_exports, render_studio
from editorial_studio.ui.telemetry import render_logs
from editorial_studio.ui.tournament import render_tournaments, tournament_exports, tournament_inputs
from editorial_studio.ui.workflow import render_workflow, workflow_inputs
from editorial_studio.ui.workspace import live_activity, readiness


def _select_saved_project():
    selected = st.session_state.get("saved_project")
    if selected:
        st.session_state["workspace_project"] = selected


def design_inputs(store, project, settings):
    stories = store.list("story", IngestedStory, project)
    identities = store.list("identity", ProvisionalIdentity, project)
    with st.expander("Publication style", expanded=bool(stories) and not identities):
        identity_inputs(store, project)
    st.subheader("Choose a design workflow")
    if not stories or not identities:
        st.caption(
            "Add a story and build a publication style to enable composition. You can follow each job in Workspace activity."
        )
        return
    library = references(store)
    routes = ["Editorial reference", "Creative spread", "Compare directions", "Magazine issue"]
    route = st.radio(
        "Create", routes, horizontal=True, index=0 if library else 1, key="design-route-" + project
    )
    if not settings.api_key.get_secret_value():
        st.info(
            "Provider credentials are missing. Local reference fitting works with art-direction selection turned off; model generation needs credentials in .env."
        )
    if route == "Editorial reference":
        if library:
            reference_composition_inputs(store, project)
        else:
            st.info(
                "No authored reference library is installed. Use Creative spread, or restore an authored reference project."
            )
    elif route == "Creative spread":
        creative_inputs(store, project)
    elif route == "Compare directions":
        tournament_inputs(store, project)
    elif len(stories) < 6:
        st.info(
            f"A magazine needs six distinct stories. Add {6 - len(stories)} more to this project."
        )
    else:
        issue_inputs(store, project)


def studio_view(store, project):
    choices = [
        "Latest result",
        "Automatic magazines",
        "Magazine issues",
        "Reference compositions",
        "Creative spreads",
        "Candidate comparisons",
        "Images and cutouts",
        "Reference library",
        "Canvas editor",
        "Identity and proofs",
    ]
    view = st.selectbox("Studio view", choices, key="studio-view-" + project)
    if view == "Latest result":
        with store.connection() as db:
            latest = db.execute(
                "SELECT kind FROM records WHERE project_id=? AND kind IN ('automatic_magazine','issue','reference_composition','creative_spread','tournament','identity') ORDER BY updated_at DESC,id DESC LIMIT 1",
                (project,),
            ).fetchone()
        view = {
            "automatic_magazine": "Automatic magazines",
            "issue": "Magazine issues",
            "reference_composition": "Reference compositions",
            "creative_spread": "Creative spreads",
            "tournament": "Candidate comparisons",
            "identity": "Identity and proofs",
        }.get(latest[0] if latest else None, "Canvas editor")
    if view == "Automatic magazines":
        if not render_automatic(store, project):
            st.info("Create a magazine in Inputs using your story and optional photographs.")
    elif view == "Magazine issues":
        if store.list("issue", IssueResult, project):
            render_issues(store, project)
        else:
            st.info(
                "No magazine is ready yet. Add six stories and choose Magazine issue in Inputs."
            )
    elif view == "Reference compositions":
        if store.list("reference_composition", ReferenceComposition, project):
            render_reference_compositions(store, project)
        else:
            st.info("Reference compositions will appear here after a fitting job completes.")
    elif view == "Creative spreads":
        if store.list("creative_spread", CreativeSpread, project):
            render_creative(store, project)
        else:
            st.info("Creative spreads will appear after a composition job finishes.")
    elif view == "Candidate comparisons":
        if store.list("tournament", TournamentResult, project):
            render_tournaments(store, project)
        else:
            st.info("Candidate comparisons will appear after a design tournament finishes.")
    elif view == "Images and cutouts":
        if store.list("story", IngestedStory, project):
            render_workflow(store, project)
        else:
            st.info("Add a story with supporting images in Inputs first.")
    elif view == "Reference library":
        if not render_reference_atlas(store, project):
            if project != "m10a-references" and references(store):
                st.caption("Shared editorial reference library")
                render_reference_atlas(store, "m10a-references")
            else:
                st.info("No authored reference library is installed yet.")
    elif view == "Identity and proofs":
        if store.list("identity", ProvisionalIdentity, project):
            render_identity(store, project)
        else:
            st.info("Create a publication style in Inputs → Design to see its proofs.")
    elif view == "Canvas editor":
        render_studio(store, project)


def export_view(store, project):
    choices = [
        "Magazine PDF",
        "Composition book",
        "Candidate book",
        "Reference book",
        "Canvas files",
        "Production PDF",
    ]
    selected = st.selectbox("What would you like to export?", choices, key="export-view-" + project)
    if selected == "Magazine PDF":
        if render_automatic(store, project, download_only=True):
            pass
        elif store.list("issue", IssueResult, project):
            issue_exports(store, project)
        else:
            st.info(
                "A reader PDF will appear after a magazine issue finishes. Use Canvas files to download a single spread."
            )
    elif selected == "Composition book":
        reference_composition_exports(store, project)
    elif selected == "Candidate book":
        tournament_exports(store, project)
    elif selected == "Reference book":
        reference_exports(store, project)
    elif selected == "Canvas files":
        render_exports(store, project)
    else:
        production_exports(store, project)


def infrastructure_controls(store, project, settings):
    with st.expander("Provider checks and response recovery"):
        st.caption(
            "These diagnostic controls are separate from the editorial workflow. Checks can incur provider charges."
        )
        with st.form("smoke"):
            kind = st.radio("Call type", ["Text", "Image"], horizontal=True)
            prompt = st.text_area("Prompt", "Describe editorial restraint in one short sentence.")
            submitted = st.form_submit_button("Queue check", disabled=not prompt.strip())
        if submitted:
            request = (
                TextRequest(
                    model=settings.text_model,
                    prompt=prompt,
                    reasoning_effort=settings.reasoning_effort,
                    max_output_tokens=settings.max_output_tokens,
                )
                if kind == "Text"
                else ImageRequest(
                    model=settings.image_model,
                    prompt=prompt,
                    quality=settings.image_quality,
                    size=settings.image_size,
                )
            )
            command = Command(project_id=project, payload=ModelCommand(request=request))
            Queue(store).submit(command)
            st.success("Provider check queued.")
        with st.form("reconcile"):
            call_id = st.text_input("Ambiguous call ID")
            recover = st.form_submit_button("Queue response retrieval")
        if recover and call_id:
            Queue(store).submit(
                Command(project_id=project, payload=ReconcileCommand(call_id=call_id))
            )
            st.success("Response retrieval queued.")


def main():
    st.set_page_config(page_title="Autonomous Atelier", page_icon="◧", layout="wide")
    st.title("Autonomous Atelier")
    st.caption("Text and photographs → editorial design → a magazine you can review and export")
    settings = load_settings()
    if not (settings.data_root / "studio.sqlite3").exists():
        st.info(
            "Initialize storage to begin. You can create this local workspace here, or run python -m editorial_studio.worker --initialize."
        )
        if st.button("Create local workspace", type="primary"):
            Store(settings.data_root)
            st.rerun()
        return
    store = Store(settings.data_root, readonly=True)
    projects = store.projects()
    st.session_state.setdefault(
        "workspace_project", "m10a-references" if "m10a-references" in projects else "my-magazine"
    )
    st.sidebar.header("Workspace")
    st.sidebar.selectbox(
        "Open saved project",
        [None] + projects,
        format_func=lambda key: key or "Choose a saved project",
        key="saved_project",
        on_change=_select_saved_project,
    )
    project = st.sidebar.text_input(
        "Project",
        key="workspace_project",
        help="Choose a saved project above, or enter a new name. Drafts stay with their project.",
    )
    try:
        identifier(project)
    except ValueError:
        st.error("Project IDs use letters, digits, underscores, or hyphens (up to 128 characters).")
        return
    st.sidebar.caption(
        "Provider configured"
        if settings.api_key.get_secret_value()
        else "Local preparation available · provider credentials missing"
    )
    st.sidebar.markdown(
        "[Setup and run](https://github.com/NarenMasterofInfinity/Autonomous-Atelier/blob/main/setupandrun.md)"
    )
    with st.sidebar:
        live_activity(store, project)
    # Keep draft widget values when stateful tabs unmount the intake controls.
    for key in list(st.session_state):
        if key.startswith(
            ("intake:", "composition-mode:", "automatic:", "input-step-", "design-route-")
        ):
            st.session_state[key] = st.session_state[key]
    requested = st.session_state.pop("next_workspace_tab", None)
    if requested:
        st.session_state["workspace_tab"] = requested
    tabs = st.tabs(
        ["Inputs", "Spread Studio", "Logs & Telemetry", "Export"],
        key="workspace_tab",
        on_change="rerun",
    )
    if tabs[0].open:
        with tabs[0]:
            readiness(store, project)
            steps = ["Create magazine", "Add material", "Design"]
            step = st.radio(
                "Workspace step",
                steps,
                horizontal=True,
                index=0,
                key="input-step-" + project,
            )
            if step == "Create magazine":
                automatic_inputs(store, project)
                with st.expander("Advanced workflows"):
                    st.caption(
                        "Use Add material and Design for manual publication styles, selected editorial programs and individual spread experiments."
                    )
            elif step == "Add material":
                workflow_inputs(store, project)
            else:
                design_inputs(store, project, settings)
    if tabs[1].open:
        with tabs[1]:
            studio_view(store, project)
    if tabs[2].open:
        with tabs[2]:
            render_logs(store, project)
            infrastructure_controls(store, project, settings)
    if tabs[3].open:
        with tabs[3]:
            export_view(store, project)


if __name__ == "__main__":
    main()
