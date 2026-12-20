# Adaptive magazine fitter plan

Status: proposed; implementation has not started.

## Product goal

Accept story text and any supplied collection of supported, decodable images. Produce a polished magazine proof using those materials without asking the user to choose titles, introductions, bylines, publication identities, editorial programs, crops, cutout boxes, enhancement settings, page counts or typography.

The user has explicitly permitted paraphrasing. The model may structure, paraphrase and condense the story for the design. Preserve the original inputs and record the resulting editorial changes. Do not invent missing authors, events, quotations or image provenance.

The system adapts the magazine to the material. It must not depend on a particular photograph orientation, a predetermined headline length, six separately entered articles or exactly twelve physical pages. Extremely long input is processed in sections; model context limits cannot silently truncate it.

"Any input" is an acceptance and adaptation requirement, not a claim that an unreadable file can be decoded or that lost photographic detail can be reconstructed perfectly. Ordinary resolution, orientation and copy-length limitations trigger automatic design decisions rather than questions. Unreadable individual files are reported and skipped while usable material proceeds. Empty submissions and total infrastructure failures receive an accurate terminal status.

## What the audit found

- `reference_studio/fitting.py` assigns images using each reference slot's `photo_index`. It does not search the uploaded collection for a better assignment.
- Reference geometry and headline line counts are largely fixed. Text can shrink within narrow limits, then the program is rejected.
- Alpha-based programs require an existing passed cutout; fitting does not prepare one automatically.
- `photos/pipeline.py` already implements a local FSRCNN x2 upscaler. Its installed, hash-pinned model is 38,973 bytes. The reference composition path does not invoke it, and the existing enhancement API only permits a 150–249 PPI source with an explicit inspected flag.
- `creative/compiler.py` rejects native photo placement below 150 PPI. Enhanced dimensions alone must not be used to conceal original source quality when this changes.
- Ingestion normalizes images to RGB, which discards uploaded transparency. Transparent source handling needs a separate correction.
- `ui/intake.py` requires title, deck, body, byline and at least one image. The UI separately asks for identity and reference choices.
- The issue contract and views require six stories and twelve pages. Flexible article and page allocation therefore touches contracts, previews and production mapping as well as the fitter.
- AI selection currently sees the first six passing compositions rather than a ranked shortlist from the entire candidate pool.

The failed WONDERLA run is the first regression case: all twelve programs were rejected: five for resolution, three for crop loss, three for missing alpha and one for headline fit.

## 1. One automatic creation job

Add an intake contract accepting raw story text and zero or more images. Keep the existing structured intake API compatible for saved work and advanced callers.

The visible default UI becomes:

1. Story text, pasted or imported.
2. Optional supporting images.
3. Create magazine.

The job prepares material, develops an editorial brief, chooses a visual identity and references, prepares image derivatives, composes and repairs layouts, reviews the complete publication and exports results. Existing manual controls remain in a collapsed advanced area and are never prerequisites. Project and command identifiers are generated internally.

Infer story boundaries when appropriate, create titles and standfirsts, select a coherent type system and palette, and determine an appropriate article and page plan. Missing bylines remain absent. With no photos, select a deliberate typographic composition using rules, shapes and color; uploading a photograph is not required.

## 2. Build a shared understanding of text and images

Create one versioned material inventory before trying layouts. For each image record orientation, dimensions, transparency, photographic or graphic character, faces, subject bounds, quiet regions, likely crop options and semantic relevance to the story. Use local measurements first and one batched visual-model analysis for judgments that need it. Existing Haar detections are evidence, not unquestionable face ground truth.

For the text, produce a structured outline, key claims, names, dates, quantities, quotations and an editorial tone. Long documents are chunked with source offsets; a full-document coverage pass follows section processing.

The output includes a relationship map between story sections and photos. Each uploaded image receives an explicit disposition: principal image, supporting frame, sequence, contact strip, detail, or duplicate of an included image. Unique supplied photos should receive a meaningful place across the publication when feasible. Do not stretch them all into hero frames or repeat one photograph merely to fill slots.

## 3. Add automatic local image preparation

Keep the existing FSRCNN x2 backend as a lightweight CPU option. Integrate it into actual placement preparation, removing the user-facing inspection prerequisite in favor of recorded automatic checks.

Evaluate `realesr-general-x4v3` as the primary restoration backend. The official model zoo describes it as a small general-image model supporting multiple output scales. Pin the weight hash, source revision and runtime dependencies. Download during setup, verify readiness before a demo, and load lazily. Benchmark it against FSRCNN on this machine before making it the default; model download size is not a runtime-memory guarantee.

Choose original, x2 or x4 output from the intended placement. Use tiled inference, bounded memory, GPU acceleration when available, and a tested CPU route. Cache by original image, model hash, scale and processing settings. Process only selected assets that need enhancement; do not upscale every image for every reference.

Preserve the original, source sampling density and enhancement lineage separately from output sampling density. Check original and enhanced crops for ringing, changed facial structure, text damage and overly synthetic detail. If enhancement is unsuitable, automatically choose a smaller placement, inset, sequence, framed full image or appropriate graphic treatment. Printed text and diagrams should retain their readable original rendering rather than be indiscriminately sharpened.

Retain uploaded alpha. For depth, contour and wrap designs, derive subject prompts automatically and run the existing MobileSAM backend. A failed cutout routes to a different image or composition mechanism. A group photograph may be better used intact; do not force it into a single-person silhouette design.

## 4. Turn references into adaptable design systems

Version each program with two kinds of constraints:

- Visual properties to preserve: headline impact, type character, image/type layering, useful contrast, reading hierarchy, intentional whitespace, rhythm and spread relationships.
- Variables the fitter may solve: photo assignment, crop position, frame proportions, headline line breaks, text-region geometry, column count, spacing, cutout use and continuation pages.

Score all supplied images against each role using semantic relevance, subject visibility, crop loss and native/enhanced suitability. Assign linked photo and alpha slots to the same source. Search a bounded set of compatible assignments; a new slot must not require inventing an extra photograph or reordering the stored original inputs.

Try distinct variants of promising programs: changed image orientation, expanded display area, adjusted reading region, full-image treatment, asymmetrical photo sequence or additional spread. Preserve cross-page bleed when it improves the composition. Group photos should keep relevant people in the crop and out of the gutter.

Keep existing captured references unchanged. Implement versioned transformation rules and family extension points, so adding references or new image treatments does not require another fitter rewrite.

## 5. Make editorial text and geometry cooperate

Use the typography engine for actual shaping, glyph bounds, wrapping and overflow measurements. Let the language model propose editorial text and composition intentions; the renderer decides whether they fit.

Solve in this order:

1. Choose sensible typefaces with glyph coverage for the actual script; measure the shaped output.
2. Reflow lines, rebalance columns, adjust region size, spacing and display hierarchy.
3. Choose among model-produced headline, deck and paragraph variants sized for the measured capacity.
4. Allocate another reading area or continuation page when material still needs room.

The model may paraphrase, condense, divide or combine sections and write display copy from the supplied story. Keep named entities, quantities, dates, negations and direct quotations accurate. Validate semantic coverage against the original story, separately from the model that rewrote it. Do not manufacture factual captions from filenames or replace unreadable passages with invented facts.

Fit unusually short copy through stronger display composition and photographic storytelling. Fit long words, URLs and mixed scripts using appropriate breaking and font fallback. Never hide overflow, overlap reading text or reduce body text below the configured readable floor merely to obtain a pass. Keep an edit map and the original text available in results without making review a blocking step.

## 6. Add a bounded repair controller

Replace one-attempt rejection with a persisted recovery sequence:

1. Diagnose an incompatible assignment or layout.
2. Try another photo/crop or an image derivative.
3. Adapt the reference's permitted geometry.
4. Request measured editorial variants when text is the bottleneck.
5. Switch to a more suitable visual family or add pages.
6. Render, inspect and compare complete candidates.

Return typed failure reasons containing the failing layer, measurements and repair options. Try cheap geometric checks before rendering or requesting model calls. Cache both successful and unsuccessful attempts. Record each chosen change and its effect.

Initial search budget: score the complete library cheaply; render up to three variants for each of the four best-fitting programs; allow up to two targeted repairs per finalist. These are adjustable starting values to benchmark, not a quality claim. Limit model calls, elapsed time and GPU memory per job. Checkpoint completed work so refreshes and restarts cannot duplicate paid calls.

If the main route fails, compose a robust alternative appropriate to the material: a group-photo sequence, small-image editorial grid, documentary photo essay, or typography-led feature. These alternatives need authored visual standards too; they must not collapse into a generic template. Retain the strongest valid candidate when a later model review is unavailable. Label infrastructure degradation clearly and never call an unreviewed output reviewed.

## 7. Review the whole publication and expose useful progress

Rank the full candidate pool before visual review; remove the current first-six selection bias. Model selection can inspect ranked contact sheets and finalist detail views. Evaluate individual spreads and the magazine sequence for image variety, typographic variety within a coherent identity, repeated layouts, unexplained empty regions, contrast and image/type integration.

The sidebar should show real recorded phases:

Preparing material → Developing the editorial direction → Preparing images → Composing pages → Improving the design → Reviewing the magazine → Exporting.

Results show the selected magazine immediately, two alternatives when available, PDF download and a compact explanation of consequential choices. More detailed text edits, source/enhanced crop comparisons and recovery attempts belong in Logs & Telemetry. Do not display fabricated percentages or ETA values before measured timings exist.

## Implementation order and dependencies

| Work package | Deliverable | Completion evidence |
| --- | --- | --- |
| A. Contracts and inventory | Raw-text intake; image/text inventory; derivative lineage; typed failures | Existing saved projects load; missing optional fields and text-only input accepted |
| B. Image assignment and preparation | Search all images; integrated small SR backend; preserved alpha; automatic cutout preparation | WONDERLA image-role probes exercise all five photos; actual local SR model runs and caches |
| C. Adaptive geometry | Versioned program variables and bounded assignment/geometry search | Portrait, landscape and group images obtain valid, visibly distinct compositions without lowering readability checks |
| D. Editorial and typography solver | Measured capacity feedback; model paraphrases; font fallback; semantic checks | Long/short input and long headlines fit without clipping; original text and edits recoverable |
| E. Flexible publication assembly | Variable story/page plan, continuity, preview, export and production mapping | One story and many stories export correctly; booklet padding is accounted for where used |
| F. Automatic orchestration and UI | One Create magazine action; recovery; progress and results | Browser demo completes from raw story plus images with no required follow-up choices |
| G. Visual validation | Real input evaluation and before/after proof books | Mechanical checks and comparative human inspection pass; known weaknesses remain documented |

Image preparation and constrained fitting come before changing the UI to promise automatic success. Flexible page assembly is necessary for the broad input contract; it cannot be simulated by shrinking all material into the old twelve-page issue. Existing production capabilities must continue to work; M11 and M12 remain on hold.

## Validation and acceptance

Use WONDERLA as a permanent regression case, then test additional inputs that were not used to tune the fitter. Cover portrait, landscape, square and panoramic images; groups, faces near edges, dark and busy scenes, transparent assets, drawings, screenshots, tiny/compressed sources, duplicates and missing images. Include short notes, long articles, very long headlines, long tokens, direct quotes, mixed scripts and long documents exceeding one model context.

Acceptance requires:

- A one-action browser run from raw story and optional images; no required byline, identity, title, cutout box or program selection.
- At least one complete proof for each valid supported test case under the declared test limits, with explicit file/infrastructure errors distinguished from layout failures.
- No clipped text, hidden overflow, accidental source changes or unreadably small body copy.
- Traceable image assignments, source and derivative dimensions, actual upscaler model/hash, enhancement decisions and complete original-input retention.
- Correct semantic preservation under paraphrasing, independently checked against source facts and reviewed on sampled proofs.
- Real-model SR integration tests and crop inspection, not only a mocked backend or a larger output pixel count.
- Several successful advanced compositions on suitable inputs: image overlays, strong display typography, cutouts, text wrap and cross-page relationships. Do not force every technique onto every image.
- Before/after render comparisons of the failing story and an independent input set at reading scale and full-spread scale. Mechanical pass rates alone cannot establish expert magazine quality.
- Measured end-to-end latency, peak memory, model calls, cache reuse and estimated cost. A repeat run reuses completed preparation and provider results.

The implementation report should distinguish an accepted input, a mechanically valid proof and a visually convincing magazine. A high acceptance rate is necessary; it is not the aesthetic target by itself.

## Model sources checked for this plan

- Existing installed backend: [FSRCNN implementation](https://github.com/Saafke/FSRCNN_Tensorflow), used through OpenCV in this repository.
- Proposed restoration candidate: [official Real-ESRGAN model zoo](https://github.com/xinntao/Real-ESRGAN/blob/master/docs/model_zoo.md), `realesr-general-x4v3`. Actual quality, CPU/GPU latency and memory must be established by a local comparison before default selection.
