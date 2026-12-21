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
export function Storyboard({
  book,
  example,
  plan,
  active,
  refs,
  service,
  busy,
  build,
  edit,
  apply,
  visit,
  choices,
  review,
}) {
  const [writing, setWriting] = useState(
    () => plan?.writing || initialMode(book),
  );
  const authored = plan?.writing && plan.writing !== "original";
  const revise = (i, patch) =>
    edit({
      ...plan,
      spreads: plan.spreads.map((s, j) => (i === j ? { ...s, ...patch } : s)),
    });
  const [featureMode, setFeatureMode] = useState(!!plan?.feature);
  const showFeature =
    service?.photoFeature &&
    writing === "create" &&
    book.photos.length > 0 &&
    book.photos.length <= 8;
  const feature = showFeature && featureMode;
  const [polish, setPolish] = useState(true);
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
                  {authored ? (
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
            {plan.feature && (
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
          <h3>One direction for the whole book</h3>
          <p>
            Plan the sequence, match photos to passages and design every spread
            together. Preview the result before replacing your layouts.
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
          <Writing mode={writing} change={setWriting} />
          {showFeature && (
            <label className="row">
              <input
                type="checkbox"
                disabled={!!busy}
                checked={featureMode}
                onChange={(e) => setFeatureMode(e.target.checked)}
              />
              Photo feature · One spread per photo with original graphics
            </label>
          )}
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
          <label className="row">
            <input
              type="checkbox"
              checked={polish}
              onChange={(e) => setPolish(e.target.checked)}
              disabled={!!busy}
            />{" "}
            Review photos and typography automatically
          </label>
          <p role="status">
            {busy ? (
              busy === "Saving" ? (
                "Saving a new version…"
              ) : (
                "Designing the book… Reopen this version in Books to resume."
              )
            ) : !valid ? (
              "Add a story or photo to begin."
            ) : !canPlan ? (
              "Use up to 16 photos and 3,600 characters."
            ) : (
              <>
                Send the full story, {book.photos.length} photo previews and{" "}
                {refs.length} references to OpenAI.{" "}
                {polish
                  ? feature
                    ? "Compares two proofs per photo with the originals. "
                    : "Includes a second pass on rendered proofs. "
                  : ""}
                {service.model} · up to 8 spreads · up to $
                {(
                  (service.outputRate *
                    (feature
                      ? polish
                        ? 11000
                        : 8000
                      : polish
                        ? 22000
                        : 10000)) /
                  1e6
                ).toFixed(2)}{" "}
                for output plus input.
              </>
            )}
          </p>
          <button
            className="solid"
            disabled={!!busy || !canPlan}
            onClick={() => {
              setFocus(null);
              build(writing, polish, feature);
            }}
          >
            <Sparkles />
            {plan ? "Plan again" : "Design book"}
          </button>
        </div>
      ) : (
        <p>Start the full studio with an API key to design a new book.</p>
      )}
    </>
  );
}
