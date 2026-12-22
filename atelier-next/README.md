# Atelier Next

[Standalone studio](examples/atelier.html) · [Design comparison](examples/compare.png) · [Orbit PDF](examples/orbit.pdf)

## Run the studio

Run `./start.sh` in this directory and open http://127.0.0.1:5182. The script builds React and starts FastAPI on loopback. On a fresh checkout install Node 22.20, Python 3.11+, then run `npm ci` and `python3 -m pip install -r requirements.txt` in a virtual environment. Use `ATELIER_OFFLINE=1 ./start.sh` to disable provider calls. The local server is a personal workspace without authentication. Keep it on loopback.

1. Edit Orbit, start blank or use Books → Wonderla if the existing local archive is present. Opening Wonderla reads the originals and copies the photos into the new local database. It moves the first line to the title and separates the closing sentence. The source is unchanged.
2. Add photos in reading order. A blank line starts another spread. Paragraphs split around 230 characters. Photo essay pairs extra photos after the opener. Choose the book style before individual layouts. Replacing images or changing book style resets individual layouts.
3. Open Compare designs, enlarge a thumbnail and select Use design. The initial candidates are local. Flight path adds SVG artwork for single-photo and text-only spreads. Preview, thumbnails and print share the selected layer geometry. Print with backgrounds enabled. Each sheet is one facing spread. Inspect text fit and crops before printing.
4. Save version creates a snapshot. Use Books to restore one. Unsaved edits disappear on reload. Server snapshots and deduplicated images live in .runtime/atelier.sqlite or ATELIER_HOME. This folder also contains the private Wonderla proof on the original workstation.
5. Opening examples/atelier.html in Chrome works offline. It uses browser IndexedDB for saved versions, separate from the server library. Browser storage can be cleared. Rebuild it with `npm run standalone`. The Vite-only dev and preview servers also use browser storage and include the reference gallery.

## Design a magazine

In the local studio, start blank and add photos and a few notes. Choose **Design book** and **Create draft**. With photo input, writing from notes is the default. Open **Design settings** for writing preferences, reference previews and visual review. Keeping or polishing supplied passages uses the existing text-preserving planner.

Atelier samples the originals for palettes and quiet regions. The optional OpenCV worker locates likely faces. These are approximate hints for composition. Locations use percentages of the untrimmed photograph. The app projects face boxes through the actual crop, zoom and focal point to flag possible cuts and binding conflicts.

With visual review enabled and local references available, Atelier compares the photographs with the catalogue by light distribution, chroma, contrast and edge density. It samples two close matches and a wildcard per publication when available, keeping pinned work. The director sees contact sheets and draws three cover compositions. To reduce repetition Atelier includes up to five recent cover descriptions in this call. These contain rounded box positions, face style, rotation and layout flags only. Previous titles, photos and prose stay out of the history. After local rendering and ink correction, a separate AI call receives the anonymous proofs, the brief and the measured concerns. The selected artwork becomes the cover. Each interior turn in this flow must carry photography, including after visual review. Its proof, composition, type direction and reference inform the interior commission. Open **Generation details → Compare cover studies** for the images and verdict. The thumbnails are saved with the book. With visual review off, the director chooses a written pitch instead.

The local catalog contains up to 45 reference studies. The 25 additions draw on [Circular 22](https://www.pentagram.com/work/circular-22), [Sight and Sound](https://www.pentagram.com/work/sight-and-sound), [The Baffler](https://www.pentagram.com/work/the-baffler) and [The New York Times Magazine](https://magculture.com/blogs/journal/the-new-york-times-magazine). Run `python3 fetch_studies.py` to restore those previews to the private local cache. The script checks each preview against its original checksum. Missing studies are omitted from the visual index. Reference imagery is used only for art direction and review.

The model then composes the front and back covers and up to eight double-page spreads. Each canvas has its own dimensions, paper and ordered layers of images, editable text, shapes, gradients and vector paths. The model assigns each photo an ink depth, crop, edge fade and blend. It can curve a line of type, use solid ink or draw an outline. A custom vector window can clip the photo itself. New magazine designs have no image fill option for text. A foreground operation uses a model-selected point to trace an optional MobileSAM contour locally. The original setting stays in place while the same subject pixels cover the intervening artwork. If tracing fails the full photo stays visible.

The app checks that the issue includes every source independently of alternate layouts. One correction request is allowed for invalid design data. Provider timeouts are never automatically replayed. The same React component draws the storyboard, the proofs and the PDF.

When review is enabled, a final model request receives the originals, notes, the full layout and rendered proofs of every canvas. After cover selection, Atelier requests alternate treatments for two turns, which may include the back. The critic compares those candidates with the original sequence and selected references. It receives notes about repeated crops and how display type relates to the pictures. Only alternatives with matching photo coverage enter the comparison. If an interior number is wrong, Atelier can recover the turn when the exact set of sources uniquely identifies it. It can choose alternatives or replace up to five canvases. The chosen front cover stays fixed. Chrome measures glyphs near the binding, small type and trim overflow. It samples the rendered background under solid lettering for potential contrast problems. These screen estimates are advisory. Atelier renders the replacements again locally for these checks. Generation details → Print detail lists concerns and estimated sampling density at the largest use of each source. Enlargement adds pixels and cannot recover missing original detail. Metrics describe the generated layout before any manual edits. If the revision loses any source, the app keeps the first draft and shows a notice. Review the final issue in the storyboard. The revised artwork is ready for human review after this pass. **Download PDF** inside the storyboard includes pending edits. **Use this book** saves the edition to Books. Older photo features retain the original cover and spread renderer.

**Check lettering** proofs a saved or edited magazine locally and returns a draft. Legacy photo-filled text becomes solid ink in this draft. Opening the old edition keeps its original appearance. **Use this book** saves the draft as a separate edition. During generation Atelier does this automatically. It renders the background and contrasting calibration passes to estimate the visible stroke area of each solid text layer. It compares the original ink with existing colours on the canvas, related tints and neutral alternatives. It changes ink only when at least 9% of the stroke area falls below the contrast target and another ink improves coverage by at least 6.5 percentage points. Open outlines need visual review. The reported percentages are screen estimates, especially when letters overlap or shading crosses them.

To enable cached FSRCNN enlargement for placements below 250 PPI, start with `ATELIER_PHOTO_PYTHON=/path/to/python ./start.sh` using the original studio's OpenCV contrib environment and pinned weights. You can persist the interpreter path by putting the same ATELIER_PHOTO_PYTHON assignment in the untracked atelier-next/.env.local file. A process environment setting takes precedence. The originals remain available when enlargement is unavailable.

Print from Chrome with backgrounds enabled, no margins, headers or footers, at 100% scale using the CSS page size. The PDF includes covers and 3 mm bleed around the 150 × 200 mm trim. With PyMuPDF installed, run `python3 feature_export.py browser.pdf MyBook` to create a reading PDF and two single-page PDFs with trim and bleed boxes. The 105 × 140 mm copy scales the bleed to 2.1 mm. Check size, bleed, colour and binding with the printer.

For the Wonderla milestone, compare the complete sequence, including the covers. Check the entrance sign at trim, faces near the fold, detail in the raft print, the transition between the slide and its drawn curves, and whether the last page earns the closing line. Use a physical proof to judge sharpness and colour.

## Download a reading copy

In the local studio, **Download PDF** exports the current edits without a save or print dialog. Generated magazines include both covers and a landscape sheet per spread. **Print** still produces individual leaves with bleed. The standalone HTML uses the browser print dialog. The local PDF renderer uses Playwright with Google Chrome (set `CHROME_PATH` for another installation). Downloads use local rendering and require no model key.

## From a note to a book

[Compare the directions](examples/editor-pick.png) · [First draft](examples/ten-words-draft.pdf) · [Edited edition](examples/ten-words.pdf)

Try Books → Ten words to a book → Choose Night Suit → Preview book. This free example starts with three photos and “Launch night. What does home look like from up there?” Read the draft in Explore or change individual headings and passages under Edit copy in the storyboard. Use this book saves a separate edition. The source notes remain in the sidebar. The final example PDF has a manual editorial pass.

For new material, choose the writing mode in Explore or Storyboard. Write from notes & photos is preselected for fewer than 160 trimmed characters, including photo-only projects. It lets the planner draft passages and headings using image details and a story arc. Polish my writing asks for a lighter edit. Keep my words preserves the source passages and is the initial selection for longer stories. The first two modes use the existing planning call and can produce original headings. Review generated passages for accuracy. The book title is retained when supplied.

In Explore, Ask for an editor’s pick → Compare proofs is optional. It sends the actual rendered prototypes and local measurement notes to Terra without design names or pitches. The recommendation is advisory. Read the strengths and weaknesses under Editor’s notes. Completing a direction passes that option’s feedback to the planner, even when you disagree with the pick. The separate review estimate appears under Design notes, outside the book generation estimate.

## Explore directions

[See the six prototypes](examples/orbit-directions.png) · [The Waiting Sky PDF](examples/orbit-selected.pdf)

Open Explore on Orbit for an instant comparison. Click an opening or interior and switch between directions to compare the same spread at full size. Choose The Waiting Sky → Preview book → Use this book to save the bundled edition without a request. The other two directions have two sample spreads each. Completing either requires the connected studio.

For a new project, edit the source and open Explore. Optionally pin references in Inspiration and enter a brief. On the sample, use New directions to access the same controls. One Terra request receives the brief, story, photo previews and up to three reference images. It proposes a shared reading order and three visual identities, each with up to two original scenes. At least two distinct usable proposals must survive. The viewer makes the creative decision. Inspect crops and folds before choosing.

Finish book renders the chosen scenes locally in Chrome. A second Terra request uses those proofs, their layer data, the remaining material and the chosen visual language to create only the outstanding spreads. The approved layouts pass through unchanged. One- and two-spread editions need no continuation. The same size limits as Storyboard apply. Estimates in the finished proposal include exploration and continuation. Reopen a checkpoint in Books to recover a result. Editing the source resets the comparison.

## Visual review

[Compare the original and proposed crop](examples/orbit-review.png) · [Refined Orbit PDF](examples/orbit-refined.pdf)

After Use this book, choose Storyboard → Visual review. For a free example, use The Waiting Sky with its original layouts. The bundled review moves the rocket away from the fold. Click either preview to enlarge it and toggle between versions. Tick Include this edit for the changes you want, then Save new edition. The original stays in Books.

Review book renders every current spread in local Chrome, including individual layout overrides. One Terra request receives rendered pages, layout data, measured issues, spread purposes and the book direction. Text and images visible on those pages are part of the request. Only run it on material you want processed by OpenAI. A request allows 3,600 output tokens including reasoning. The editor can propose zero to three spread edits. Each adjustment targets a numeric property of an existing layer. Changes can pan and zoom a photo within its frame, shift elements, resize type and adjust opacity or stroke. The renderer checks the revised text locally. Layout changes & text checks shows the values. Check crops and composition by eye. Each live review has its own recoverable version in Books.

### Rethink a spread

[Compare the endings](examples/orbit-redesign.png) · [Orbit with the new closing spread](examples/orbit-recomposed.pdf)

Open Storyboard → Visual review → Rethink a spread. Select a spread or let the editor choose. Add an optional preference and select Design alternatives. One Terra call sees the book proofs and layout data, plus the target copy and reduced source images. Automatic selection includes those materials for all spreads. The request allows 4,800 output tokens, or 6,400 when you select Lead with typography. The model proposes two complete layouts. Layouts that repeat the content geometry or omit required content are dropped. Click an option to see it in sequence, or enlarge a proof to switch between options. Save new edition applies only the selected composition and preserves other layouts, including manual overrides. The original remains in Books.

For a free demo, save the rocket crop in The Waiting Sky and reopen Storyboard → Visual review. The bundled comparison shows two new endings for the cropped edition. Night without edge is the one in the PDF.

## Compose type

[Typography comparison](examples/orbit-typography.png) · [Editor](examples/orbit-type-editor.png) · [Generated edition](examples/orbit-typeset.pdf) · [Hand-set edition](examples/orbit-composed.pdf)

Choose Compare designs → Compose type on any scene. Pick Heading or Body. Break after divides a phrase into independent frames. A single-word heading can split between graphemes. Drag the outlined frame to position it or pull its corner to resize. Set alignment, direction, size, spacing, ink and typeface separately. DM Sans supports variable weight. Size is a maximum in percent of spread width. Type shrinks to fit. Use typography applies the layout. Save version keeps the result in Books. This editor works offline.

For model-led composition, open a saved book and choose Storyboard → Visual review → Rethink a spread → Lead with typography. The model places the original words into frames. It can also use these frames during normal generation. Local print checks measure each frame separately. Inspect overlap, crops and reading order visually. PDF text remains selectable, though extraction tools may read separate columns out of order.

In Orbit, the free typography comparison follows the Night without edge edition. The hand-set example takes Horizon light and moves its three heading frames across the spread.

### Lettering & depth

[Four editable treatments](examples/lettering-studies.jpg) · [Two model-generated openings](examples/lettering-ai.jpg) · [Orbit lettering proof](examples/lettering.pdf)

[View the revised Orbit photo sequence](examples/orbit-light.pdf). To reproduce the treatment on the three Orbit spreads, open Compare designs and use Behind the launch, Close portrait and Afterglow in order. The portrait and panoramic treatments work with any single photograph. Their gradients blend the image into the paper in previews, proofs and printed pages.

Open Compare designs on the sample launchpad. Behind the launch uses a traced rocket silhouette. Daylight fills the letters with the photograph. High arc curves a line of text. Signal uses custom vector capitals. Select Compose type → Heading → Lettering & depth to apply these effects yourself. They also work in the standalone edition. When requesting a new composition, select Lead with typography and describe the desired effect in your brief.

- Trace subject hides lettering inside the shape you mark on the spread. Tap at least three points and drag to refine the edge. Choose Done tracing. The polygon stays fixed while the type moves. Retrace it if the photograph moves.
- Letter fill uses a source photograph cropped to the type frame. Use a strong silhouette against a simple background.
- Curve bends a single line. Positive values arch upward. Split longer titles first.
- Drawn caps uses an original geometric alphabet with adjustable stroke and width. It supports A–Z, digits and spaces. Other text falls back to the regular font.

Artwork requires visual review at print size. The local checker measures regular text separately. Drawn capitals export as paths. Chrome preserved extractable text for the other treatments in the sample PDFs. Check the final PDF with your print workflow.

## Book themes

Each new storyboard assigns heading, lead and reading faces plus a palette. The renderer applies those roles before measuring the draft and any AI revisions. Explore derives the roles from each direction’s opening spreads and keeps them through completion. The model can change scale, alignment, tracking and curves between pages. Manual layout and type choices remain editable. Open Storyboard → Generation details for the selected theme.

[Four live test books, ten spreads](examples/theme-proofs.pdf) cover a black-and-white poster, a two-photo story from notes, a text-only essay and a four-photo sequence. Run `npm run standalone` and `node theme-test.mjs` from this folder to reproduce the proofs from saved scenes without model calls. This uses Chrome, pdfunite and the repository’s scikit-image fixtures. The test checks heading families, source photo coverage, preserved passages and text overflow. Inspect artistic lettering and crops visually. The palette guides the model, so a contrast adjustment can use a color outside it.

## Storyboard for verbatim or polished copy

Open Books → Orbit · AI edition to inspect the [automatic print proof](examples/orbit-auto.pdf) from ten words and three sample images. The model composed and reviewed these pages. The example is free to reopen and contains no manual spread overrides.

Design book now includes an automatic print review by default. Chrome renders the draft locally. A second Terra call receives the proofs, layout data and passages, and proposes revised scenes. The renderer rechecks readability, adjusts the space between adjacent body runs from measured line positions, and keeps the draft where revisions introduce more measured problems. The original copy and image assignments stay fixed during review. Find the review summary and total estimate under Generation details. Clear the review checkbox for a single call. The additional output budget is 1,000 tokens plus 1,550 per spread, capped at 12,000. Input is billed separately.

[Full Orbit publication](examples/orbit-publication.pdf) · [Storyboard](examples/orbit-storyboard.png)

For the Orbit sample, select Storyboard → Design book. For personal photo projects, open Design book → Design settings and select Keep my words or Polish my writing to use the text-preserving planner. One Terra request receives the title, all story blocks, up to 16 reduced photo previews, and up to three visual references. It chooses a creative concept, visual language, spread count, narrative roles, display headings, photo sequence and editable scene geometry for every spread. The renderer places the approved wording for the selected writing mode. The server checks that the blocks stay in order, the photo assignments cover every input once, and the scene bindings match. This mode supports 1–8 spreads, 16 text blocks, 3,600 story characters, 500 characters and two photos per spread. Long paragraphs are split automatically. The 10,000-token output budget includes reasoning, so dense books may need a shorter brief. No Sol fallback.

The proposal is a saved checkpoint. Inspect each thumbnail, review the source mapping, then select Use this book to save a separate edition. Edit spread takes you to the corresponding layout in the studio. The storyboard reflects individual overrides. Changing source material returns to manual layout. Reopen the saved edition in Books to restore the original plan. Historical versions remain untouched.

For a free demonstration, open the standalone studio with its bundled Orbit storyboard, or choose Preview Orbit example in the full studio with the initial sample loaded. This sample was produced by the real Terra planner and saved in src/orbit.json. It uses only example imagery. The PDF shows facing pages together, without separate covers or print imposition.

## Compare and refine

[Orbit print proof](examples/flight.pdf) · [Before and after](examples/fit.png)

Open Compare designs, then **Check & fit locally** on a direction. Chrome renders the actual React spread at 1500 × 1000, hides the text, and measures background luminance under each text line. The review uses a lower-decile contrast estimate and font and overflow measurements. It tries one type or contrast adjustment, measures again and offers the revised design only if the combined score improves. These are heuristics for comparing proofs, not accessibility or print certification. Nothing leaves the local server.

Click a preview to enlarge it, then **Critique & refine** to request one AI critique and revised composition. Review the original and revision side by side before choosing. The revised version is remeasured locally. A failed request leaves the original in Books. Reopen the saved checkpoint for each past review. The local and AI checks require the full server, Node on its PATH and Chrome (CHROME_PATH, default /usr/bin/google-chrome). The standalone HTML supports viewing and printing vector designs.

## Optional AI

The backend reads OPENAI_API_KEY or OPENAI_KEY from the process or the parent .env. Design book, Generate pair and Critique & refine send paid requests. Critique & refine also sends the spread layout, measured issues and 1500 × 1000 proof, with no Sol fallback. The server uses the OpenAI Responses API directly and ignores custom provider URLs and the parent model setting. Spread requests send the current heading, body, up to two reduced photo previews and up to three reference previews. Pin references in Inspiration to prioritize them. Remaining slots use tag matches and publication diversity. Source and reference images are resized locally to a maximum edge of 576 pixels.

The default director is [GPT-6.1 Terra](https://developers.openai.com/api/docs/models/gpt-6.1-terra) with medium reasoning and a 3,400-token output limit per attempt. Compare designs → Cost & recovery allows a single [GPT-6.2 Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol) fallback for a completed but invalid pair. This option starts off. Terra uses $1 input and $5 output per million tokens, Sol $2 and $10. Insights adds up reported tokens for the pair at standard rates before cache adjustments. It is an estimate, not a billing ledger.

Every generation saves a snapshot in Books. Reopen that version after a page reload to resume monitoring the same job. A successful generation attaches a pair to that snapshot. Selecting a design from a comparison with AI candidates creates a separate saved version. On failure the last pair and selected layout stay intact. If the server stops mid-call, the single-worker studio marks outstanding jobs interrupted at startup. It never automatically resends those requests. A new generation starts a separate paid job.

A 429 or 503 may trigger one retry after a short delay. Timeouts, refusals, incomplete responses, credential errors and quota exhaustion do not trigger another model call. A retry consumes the recovery slot, so the server makes at most two attempts total. Checking status and reopening saved results are free. The browser renders validated layer data with a fixed vocabulary. There is no automatic ranking.

The 20 references use metadata from ../config/references.yaml and previews from ../data/references. They stay outside the bundle. Source links and credits are in references.json. Sample assets are from scikit-image, credited in public/sample/manifest.json.

## Tests

After building, run `bash test-local.sh` for backend, recovery and PDF checks. It requires Chrome, Node and pdftotext. It starts a stub on port 5187 with temporary storage. For backend tests only, run `python3 -m unittest test_studio -v`. These tests mock provider traffic. With the server running, `npm test` exercises basic controls and `node review.mjs` tests saved versions, comparison and the Wonderla fixture with the local source database available. For a disposable review library launch the server with ATELIER_HOME pointing at a temporary directory. Set CHROME_PATH if Chrome is outside /usr/bin/google-chrome. Tests write screenshots and PDFs under /tmp. Review uses the local example and never requests paid designs.

## Further development

The current release includes publication-wide storyboarding, spread comparison, saved versions and a director with bounded recovery. The next experiment is a blind visual comparison using live model outputs. The remaining architecture below describes proposed extensions.

### 1. Extend the snapshot API

Move longer jobs to a cancellable worker, add progress events and store candidate revisions independently. Preserve selected scene IDs across regeneration. Extract original photo analysis and native rendering through adapters when needed.

### 2. Reference-guided creative work

Start with the existing 20 references plus handpicked additions for missing styles. Prioritize covers, quiet reading pages, expressive type, intimate photo essays and complete sequences. Aim for 30–50 diverse examples before scaling. Store publication, source, credit, tags and visual observations. Retrieve three to five complementary images from tags and pins first. Introduce embeddings only if relevance is weak. Send actual previews to a vision model when permitted. Keep reference pixels separate from printable assets.

A single durable worker coordinates specialist tasks using small typed JSON artifacts. No autonomous agent chat or permanent agent pool. Reuse results by material hash, model, prompt version and stage inputs.

| Task | Input and output | Execution |
| --- | --- | --- |
| Material analyst | Text and photo thumbnails to themes, focal regions and suggested photo roles | Local image measurements plus one small vision call |
| Reference curator | Brief and pins to a diverse shortlist | Local retrieval, cached descriptions |
| Creative director | Brief and reference previews to a book identity and two different composition concepts | One economical multimodal call |
| Spread designers | Each concept to editable scene instructions and typography | Parallel calls only when geometry needs independent work |
| Renderer | Scene to PNG and print proof with measured text fit | Local Chromium with HTML/CSS and SVG, compared with native geometry |
| Visual judge | Actual renders and brief to a preferred candidate and specific edits | User preference first, optional small vision call |
| Reviser | Winning scene and critique to a targeted patch | One optional pass, keep both versions |

Start with an economy model selected from provider-supported multimodal models after checking current pricing. Explicitly configure allowed model IDs, rates and maximum spend per run. Default to local mode if absent. Estimate costs before dispatch, account for image inputs and output tokens, log actual usage and skip work that cannot fit. No automatic upgrade to premium models or paid image generation. First experiment uses a single director call returning two scene proposals, local rendering and human comparison. Split roles into extra calls only when comparison demonstrates a benefit.

### 3. Grow into a book

Plan the reading sequence once. Each spread gets a narrative purpose, source ranges, photo IDs, type scale and visual energy. Give the designer access to custom regions, layers, paths, masks and typography. Compile model-authored scene data into HTML/CSS and SVG using local assets. Experiment with isolated script-free markup for designs the scene schema cannot express. Feed measured failures back to the designer. Store the best render even if a later attempt deteriorates.

Compare the complete contact sheet and selected detail crops, then revise only the weak spreads. Add reader-order single-page PDF output and source coverage checks. Defer production certification, approval workflows and separate editorial verification agents during exploration.

### 4. Decide what improves quality

Test Orbit, the existing Wonderla material with permission for any external processing, a text-heavy essay and a photo-led story. Compare the current baseline, a reference-inspired proposal and an independent proposal blind. Record human preference, visual hierarchy, photo relevance, readability, pacing, time to first preview and actual cost. Inspect what changed after each critique. Add extra calls only where human preference improves.

### Development responsibilities

First agree on project, scene and candidate contracts. Then UI work can use recorded responses while a backend developer builds storage and events, and a rendering developer implements the scene compiler. A test reviewer checks repeatability, visual regressions and that the selected candidate reaches the PDF. These are separable work packages, not required paid runtime agents.
