# Autonomous Atelier

Autonomous Atelier turns stories and photographs into designed magazine spreads and complete issues. It combines AI art direction with a local layout and rendering engine, keeping each design editable and connected to its original copy and images.

The studio is built around the relationship between photography and typography: large display words, text over images, subjects appearing in front of type, image-filled lettering, and compositions that continue across facing pages. A reusable reference library gives the system concrete design relationships to work with.

## What it can do

| Capability | What it provides |
| --- | --- |
| Automatic creation | Paste a story and optionally upload photographs. The studio prepares editorial copy, chooses typography and references, prepares images and assembles a variable-length magazine. |
| Story and photo preparation | Analyse image quality, faces, transparency, subjects and useful space; match photographs to design roles across the full collection. |
| Local image enhancement | Use small, pinned super-resolution models and automatic subject cutouts, retaining originals and enhancement history. |
| Editorial identity | Define fonts, colours, spacing, reading sizes and visual direction for a consistent publication. |
| Reference-based composition | Adapt captured designs to new stories while retaining their typography, layering, image relationships and reading areas. |
| Creative exploration | Generate and compare alternative concepts and layouts, with bounded repair attempts and recorded model feedback. |
| Expressive page design | Use cutouts, masks, gradients, outlined or rotated type, text along paths, irregular text flow and image-filled letterforms. Available rendering techniques extend beyond the reference fitter's supported layouts. |
| Magazine assembly | Allocate pages to the supplied material, retain front/back cover order and facing spreads, and export a reader PDF. The advanced issue workflow also supports a fixed twelve-page edition. |
| Review and revision | Inspect full spreads and full-resolution detail crops, check source coverage and readability, edit scenes, restore earlier versions and revise individual issue spreads. |
| Export and traceability | Export PDF proofs and editable scenes; run separate production checks; inspect provider requests, visible responses, usage, estimated costs and recovery history. |

## From material to magazine

```mermaid
flowchart LR
    A[Story and optional photos] --> B[Editorial direction and image preparation]
    B --> C[Adaptive composition and review]
    C --> D[Magazine preview and PDF]
    C -->|Repair copy or layout| C
```

Automatic creation can paraphrase and condense the story, with a separate factual comparison against the original. The fitter measures actual text, tries compatible photo assignments, prepares image derivatives and recovers through alternate geometry or publication layouts. Original material and editorial changes remain available. When model access fails, the local route retains source text and records the missing model review. Manual workflows remain available for exact-copy experiments.

## Explore the studio

The application has four work areas:

- **Inputs:** paste or import a story, optionally add photographs, and click **Create magazine**. Manual story and design controls remain available as advanced workflows. Live activity shows preparation and generation progress.
- **Spread Studio:** choose a focused view for references, candidates, magazine pages, images or the canvas editor.
- **Logs & Telemetry:** inspect detailed jobs, model requests, usage, estimated costs and recoveries.
- **Export:** download proofs and scenes, or request a production check.

## Run locally

Follow [Setup and run](setupandrun.md) for first-time installation, required assets, daily startup and troubleshooting.

Create and activate a virtual environment using your preferred environment manager. A new machine also needs the native rendering libraries and local assets described in the [technical architecture](architecture_technical.md#local-environment). Generated projects, photographs, model weights and exports are kept outside Git, so cloning the source does not restore an existing studio library.

Create `.env` from [.env.example](.env.example) if needed, then set `OPENAI_API_KEY` or `OPENAI_KEY`. Model and runtime settings live in [config.yaml](config.yaml).

From the repository root, with your virtual environment activated:

```bash
python -m editorial_studio.worker --initialize
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Activate the same environment in a second terminal and run the worker so queued jobs can execute:

```bash
python -m editorial_studio.worker
```

Composition and model-review jobs can send selected copy and images to the configured provider and incur charges. Browsing saved results and downloading exports do not start model calls.

## Understand the design

- [Domain architecture](architecture_domain.md): the editorial ideas and workflow, explained in everyday language.
- [Technical architecture](architecture_technical.md): processes, modules, data storage, rendering and recovery.

The source includes automated tests, pinned dependency metadata and verification scripts. Run the test suite with `python -m pytest -q` from the prepared environment.

The reference library is curated; automatic reference ingestion and automatic skill generation are disabled. Visual proofs and model reviews support an editor's judgment. Production exports require their own checks and are RGB proofs, without PDF/X or printer-specific certification.

## License

[MIT](LICENSE).
