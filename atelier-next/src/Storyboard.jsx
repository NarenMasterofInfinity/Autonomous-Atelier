import { Writing, initialMode, modes } from "./Writing.jsx";
import React, { useState } from "react";
import { Sparkles, ChevronLeft, ChevronRight } from "lucide-react";
import { Scene } from "./design.jsx";

const faces = { serif: "DM Serif Display", sans: "DM Sans", poster: "Anton" };
export function plannedPages(book, plan) {
  return plan.spreads.map(({ text, photos, heading, scene, printPhoto }) => ({
    text,
    heading,
    scene,
    img: printPhoto
      ? { ...book.photos[photos[0]], url: printPhoto }
      : book.photos[photos[0]],
    second: book.photos[photos[1]],
  }));
}
function Copy({ scene, active, onEdit }) {
  if (!scene.layers.some((l) => l.kind === "type")) return null;
  return (
    <details className="editCopy">
      <summary>{active ? "Read copy" : "Edit copy"}</summary>
      {scene.layers.map(
        (l, k) =>
          l.kind === "type" &&
          (active ? (
            <p key={k}>{l.text}</p>
          ) : (
            <textarea
              maxLength={450}
              aria-label={"Text " + (k + 1)}
              key={k}
              value={l.text}
              onChange={(e) => {
                const layers = scene.layers.map((item, j) =>
                  j === k ? { ...item, text: e.target.value } : item,
                );
                onEdit(
                  { ...scene, layers },
                  layers
                    .filter((item) => item.kind === "type")
                    .map((item) => item.text)
                    .join("\n"),
                );
              }}
            />
          )),
      )}
    </details>
  );
}
export function Storyboard({
  book,
  example,
  plan,
  active,
  photoBook,
  progress,
  refs,
  service,
  busy,
  build,
  edit,
  apply,
  download,
  proofInk,
  visit,
  choices,
  review,
}) {
  const [writing, setWriting] = useState(
    () => plan?.writing || (photoBook ? "create" : initialMode(book)),
  );
  const authored = plan?.writing && plan.writing !== "original";
  const revise = (i, patch) =>
    edit({
      ...plan,
      spreads: plan.spreads.map((s, j) => (i === j ? { ...s, ...patch } : s)),
    });
  const directed = plan?.feature?.directed;
  const [polish, setPolish] = useState(true);
  const creative = writing === "create" && book.photos.length > 0;
  const [focus, setFocus] = useState(null);
  const pages = plan ? plannedPages(book, plan) : [];
  const valid = !!book.story.trim() || book.photos.length > 0;
  const canPlan =
    valid && book.photos.length <= 16 && book.story.trim().length <= 3600;
  return (
    <>
      {plan && (
        <>
          <div className="boardIntro">
            <div>
              <small>
                {pages.length * 2 + (plan.feature ? 2 : 0)} PAGES · {plan.model}
              </small>
              <h2>{plan.concept}</h2>
              <p>{plan.direction}</p>
              {plan.feature && (
                <small>Print includes covers · 150 × 200 mm + 3 mm bleed</small>
              )}
              {plan.reviewNotice && <small>{plan.reviewNotice}</small>}
              {authored && (
                <small>{modes[plan.writing]} · Original notes preserved</small>
              )}
              {plan.revision && (
                <small>
                  Revised spreads ·{" "}
                  {plan.revision.edited.map((i) => i + 1).join(", ")}
                </small>
              )}
            </div>
            {directed && proofInk && (
              <button disabled={!!busy} onClick={proofInk}>
                {busy === "Checking ink" ? "Checking…" : "Check lettering"}
              </button>
            )}
            {download && (
              <button
                type="button"
                disabled={!!busy || plan.spreads.some((b) => !b.heading.trim())}
                onClick={download}
              >
                {busy === "Preparing PDF" ? "Preparing…" : "Download PDF"}
              </button>
            )}
            {active ? (
              review ? (
                <button className="solid" onClick={review} disabled={!!busy}>
                  Visual review
                </button>
              ) : (
                <span>In use</span>
              )
            ) : (
              <button
                disabled={!!busy || plan.spreads.some((b) => !b.heading.trim())}
                className="solid"
                onClick={apply}
              >
                Use this book
              </button>
            )}
          </div>
          {focus !== null && (
            <div className="row">
              <button onClick={() => setFocus(null)}>All spreads</button>
              <div className="controls">
                <button
                  disabled={focus === 0}
                  aria-label="Previous proof"
                  onClick={() => setFocus(focus - 1)}
                >
                  <ChevronLeft />
                </button>
                <button
                  disabled={focus === pages.length - 1}
                  aria-label="Next proof"
                  onClick={() => setFocus(focus + 1)}
                >
                  <ChevronRight />
                </button>
              </div>
            </div>
          )}
          {directed && focus === null && (
            <div className="boardCovers">
              {["front", "back"].map((side) => (
                <figure key={side}>
                  <Scene scene={plan.feature[side]} />
                  <figcaption>
                    {side === "front" ? "Front" : "Back"} cover
                  </figcaption>
                  <Copy
                    scene={plan.feature[side]}
                    active={active}
                    onEdit={(scene) =>
                      edit({
                        ...plan,
                        feature: { ...plan.feature, [side]: scene },
                      })
                    }
                  />
                </figure>
              ))}
            </div>
          )}
          <div className="boards">
            {pages.map((page, i) => {
              const frame = plan.spreads[i];
              if (focus !== null && focus !== i) return null;
              return (
                <article key={i}>
                  <button
                    className="boardImage"
                    aria-label={"Inspect spread " + (i + 1)}
                    onClick={() => setFocus(focus === null ? i : null)}
                  >
                    <Scene
                      scene={(active && choices[i]) || page.scene}
                      title={page.heading}
                      page={page}
                    />
                  </button>
                  <div className="row">
                    <strong>
                      {i * 2 + 1}–{i * 2 + 2} · {frame.role}
                    </strong>
                    {active && (
                      <button className="link" onClick={() => visit(i)}>
                        Edit spread →
                      </button>
                    )}
                  </div>
                  {directed ? (
                    <Copy
                      active={active}
                      scene={page.scene}
                      onEdit={(scene, text) => revise(i, { scene, text })}
                    />
                  ) : authored ? (
                    <details className="editCopy">
                      <summary>{active ? "Read copy" : "Edit copy"}</summary>
                      {active ? (
                        <>
                          <strong>{page.heading}</strong>
                          <p>{page.text}</p>
                        </>
                      ) : (
                        <>
                          <label>
                            Heading
                            <input
                              maxLength={64}
                              aria-label="Heading"
                              value={page.heading}
                              onChange={(e) =>
                                revise(i, { heading: e.target.value })
                              }
                            />
                          </label>
                          {page.scene.layers.some((l) => l.kind === "body") ? (
                            <label>
                              Passage
                              <textarea
                                aria-label="Passage"
                                value={page.text}
                                maxLength={500}
                                onChange={(e) =>
                                  revise(i, { text: e.target.value })
                                }
                              />
                            </label>
                          ) : (
                            <p>Image-only spread</p>
                          )}
                        </>
                      )}
                    </details>
                  ) : (
                    <p>{frame.purpose}</p>
                  )}
                  <details>
                    <summary>Source & layout</summary>
                    <p>{((active && choices[i]) || page.scene).reason}</p>
                    <p>
                      {frame.photos
                        .map((k) => book.photos[k].name)
                        .join(" · ") || "Text only"}
                    </p>
                    <p>{authored ? book.story || "Photos only" : page.text}</p>
                  </details>
                </article>
              );
            })}
          </div>
          <details>
            <summary>
              Generation details · ${plan.estimate.toFixed(4)} estimated
            </summary>
            <p>
              {plan.input} input tokens · {plan.output} output tokens ·{" "}
              {plan.effort} reasoning
            </p>
            {plan.theme && (
              <>
                <p>
                  Headings · {faces[plan.theme.heading]}
                  <br />
                  Leads · {faces[plan.theme.lead]}
                  <br />
                  Reading · {faces[plan.theme.reading]}
                </p>
                <div className="themePalette">
                  {plan.theme.palette.map((color, i) => (
                    <span key={i}>
                      <i style={{ backgroundColor: color }} />
                      {color}
                    </span>
                  ))}
                </div>
              </>
            )}
            {plan.comparison && (
              <>
                <p>{plan.comparison.assessment}</p>
                <p>
                  Compared two compositions per spread against the originals.
                </p>
              </>
            )}
            {plan.identity && (
              <>
                <p>{plan.identity.typography}</p>
                <p>{plan.identity.gesture}</p>
                <details>
                  <summary>
                    {plan.identity.proofs
                      ? "Compare cover studies"
                      : "Art direction proposals"}
                  </summary>
                  {plan.identity.proofs && (
                    <>
                      <div
                        style={{
                          display: "grid",
                          gridTemplateColumns: "repeat(3, minmax(0,1fr))",
                          gap: "8px",
                        }}
                      >
                        {plan.identity.proofs.map((url, i) => (
                          <img
                            key={i}
                            style={{
                              width: "100%",
                              outline:
                                i === plan.identity.selected
                                  ? "2px solid currentColor"
                                  : "none",
                            }}
                            src={url}
                            alt={"Cover study " + (i + 1)}
                          />
                        ))}
                      </div>
                      <p>{plan.identity.assessment}</p>
                    </>
                  )}
                  {plan.identity.proposals.map((t, i) => (
                    <p key={i}>
                      {i === plan.identity.selected ? "Selected · " : ""}
                      {t}
                    </p>
                  ))}
                </details>
              </>
            )}
            {plan.designReview && (
              <>
                <p>{plan.designReview.assessment}</p>
                {plan.designReview.compared?.length > 0 && (
                  <p>
                    Compared {plan.designReview.compared.length} alternative
                    layouts · selected {plan.designReview.selected.length}
                  </p>
                )}
                <p>
                  Redesigned ·{" "}
                  {plan.designReview.changed
                    .map((i) =>
                      i === 0
                        ? "Front cover"
                        : i > pages.length
                          ? "Back cover"
                          : "Spread " + i,
                    )
                    .join(", ") || "No changes"}
                </p>
              </>
            )}
            {directed && (
              <p>
                Local 2× enlargements · {plan.enlarged} of {book.photos.length}
              </p>
            )}
            {plan.sampling && (
              <details>
                <summary>Print detail</summary>
                {[
                  plan.feature.front,
                  ...plan.spreads.map((s) => s.scene),
                  plan.feature.back,
                ].map((board, i) => {
                  const changes = board.inkReview?.filter(
                    (r) => r.from !== r.to,
                  );
                  return changes?.length ? (
                    <details key={i}>
                      <summary>
                        {board.name} · {changes.length} contrast{" "}
                        {changes.length === 1 ? "adjustment" : "adjustments"}
                      </summary>
                      {changes.map((r) => (
                        <p key={r.layer}>
                          “{board.layers[r.layer].text.slice(0, 42)}” ·
                          low-contrast strokes {r.before}% → {r.after}%
                        </p>
                      ))}
                    </details>
                  ) : null;
                })}
                {plan.sampling.map((s) => (
                  <p key={s.source}>
                    Photo {s.source + 1} · {s.native} ppi at largest use
                    {s.effective !== s.native &&
                      ` · ${s.effective} ppi after enlargement`}
                  </p>
                ))}
                {[
                  plan.feature.front,
                  ...plan.spreads.map((s) => s.scene),
                  plan.feature.back,
                ].map((b, i) =>
                  b.observations?.length ? (
                    <p key={i}>
                      {b.name} · {b.observations.join(" · ")}
                    </p>
                  ) : null,
                )}
              </details>
            )}
            {plan.feature && !directed && (
              <p>
                Local 2× enlargements ·{" "}
                {plan.spreads.filter((s) => s.printPhoto).length} of{" "}
                {plan.spreads.length}
              </p>
            )}
            {plan.artNotice && <p>{plan.artNotice}</p>}
            {plan.spreads.map(
              (s, i) =>
                s.scene?.layers.some((l) => l.contour) && (
                  <p key={i}>
                    Spread {i + 1} · {plan.portraits?.[s.photos[0]]?.idea}
                  </p>
                ),
            )}
            {plan.printReview && (
              <>
                <p>{plan.printReview.assessment}</p>
                <p>
                  Revised spreads ·{" "}
                  {plan.printReview.edited.map((i) => i + 1).join(", ") ||
                    "None"}
                </p>
              </>
            )}
            <p>References · {plan.references.join(", ") || "None"}</p>
          </details>
        </>
      )}
      {!plan && (
        <>
          <h3>{book.title || "Your book"}</h3>
          <p>
            {creative
              ? "Atelier will design both covers and compose the spreads around your photos."
              : "Preview the sequence before replacing your layouts."}
          </p>
        </>
      )}
      {example && (
        <button className="compareBtn" onClick={example}>
          Preview Orbit example · Free
        </button>
      )}
      {service?.model && service?.storyboard ? (
        <div className="aiRow">
          <details>
            <summary>Design settings</summary>
            <Writing mode={writing} change={setWriting} />
            {creative ? (
              <p>
                Atelier selects up to three references, including your pins.
              </p>
            ) : (
              <div className="refRow">
                {refs.map((r) => (
                  <img
                    key={r.id}
                    title={r.title}
                    alt={r.title}
                    src={"/api/references/" + r.id}
                  />
                ))}
              </div>
            )}
            <label className="row">
              <input
                type="checkbox"
                checked={polish}
                onChange={(e) => setPolish(e.target.checked)}
                disabled={!!busy}
              />{" "}
              Review photos and typography automatically
            </label>
          </details>
          <div role="status">
            {busy ? (
              busy === "Preparing PDF" ? (
                "Preparing PDF…"
              ) : busy === "Saving" ? (
                "Saving a new version…"
              ) : (
                progress ||
                "Designing the book… Reopen this version in Books to resume."
              )
            ) : !valid ? (
              "Add a story or photo to begin."
            ) : !canPlan ? (
              "Use up to 16 photos and 3,600 characters."
            ) : (
              <>
                OpenAI · {book.photos.length} photos ·{" "}
                {creative ? "Visual index and up to 3" : refs.length} references
                · {polish ? "With visual review" : "First draft"}
                <details>
                  <summary>Model and cost</summary>
                  Your notes, image previews and references go to{" "}
                  {service.model}.{" "}
                  {polish && "Review includes rendered proofs."} Up to $
                  {(
                    (service.outputRate *
                      (creative
                        ? polish
                          ? 37450
                          : 25000
                        : polish
                          ? 22000
                          : 10000)) /
                    1e6
                  ).toFixed(3)}{" "}
                  for output plus input.
                </details>
              </>
            )}
          </div>
          <button
            className="solid"
            disabled={!!busy || !canPlan}
            onClick={() => {
              setFocus(null);
              build(writing, polish);
            }}
          >
            <Sparkles />
            {plan ? "Design again" : photoBook ? "Create draft" : "Design book"}
          </button>
        </div>
      ) : (
        <p>Start the full studio with an API key to design a new book.</p>
      )}
    </>
  );
}
