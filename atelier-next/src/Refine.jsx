import { Composition, RedesignRequest } from "./Composition.jsx";
import React, { useState } from "react";
import { Scene } from "./design.jsx";
import { plannedPages } from "./Storyboard.jsx";

export function Refine({
  book,
  plan,
  choices,
  review,
  service,
  busy,
  start,
  redesign,
  save,
}) {
  const [included, setIncluded] = useState([]);
  const [focus, zoom] = useState(null);
  const pages = plannedPages(book, plan);
  const live = service?.refine && service.model;
  const cost = live ? ((service.outputRate * 3600) / 1e6).toFixed(3) : null;
  const request = live && (
    <div className="row reviewRequest">
      <small>
        Send {pages.length} rendered spreads, layout data and the book direction
        to OpenAI · {service.model} · up to ${cost} for output plus input per
        request.
      </small>
      <button
        className="solid"
        onClick={() => {
          setIncluded([]);
          zoom(null);
          start();
        }}
        disabled={!!busy}
      >
        Review book
      </button>
    </div>
  );
  if (busy)
    return (
      <p role="status">
        {busy === "Saving"
          ? "Saving edition…"
          : "Reviewing the book and measuring changes… Reopen this version in Books to resume."}
      </p>
    );
  const rethink = (
    <RedesignRequest pages={pages} service={service} start={redesign} />
  );
  if (review?.redesign)
    return (
      <Composition
        pages={pages}
        review={review}
        choices={choices}
        request={
          <>
            {rethink}
            {live && (
              <details>
                <summary>Review the original edition</summary>
                {request}
              </details>
            )}
          </>
        }
        save={save}
      />
    );
  if (!review)
    return (
      <>
        <div className="boardIntro">
          <div>
            <h2>{plan.concept}</h2>
            <p>
              Check the whole sequence for awkward crops, spacing and
              typography. Compare up to three proposed edits before saving.
            </p>
          </div>
        </div>
        {request}
        {rethink}
      </>
    );
  return (
    <section className="artReview">
      <div className="boardIntro">
        <div>
          <small>
            {pages.length} SPREADS · {review.changes.length} PROPOSED{" "}
            {review.changes.length === 1 ? "EDIT" : "EDITS"}
          </small>
          <h2>{plan.concept}</h2>
          <p>{review.assessment}</p>
        </div>
        {review.changes.length > 0 && (
          <button
            className="solid"
            disabled={!included.length}
            onClick={() => save(included)}
          >
            Save new edition{included.length ? " · " + included.length : ""}
          </button>
        )}
      </div>
      {rethink}
      {review.skipped > 0 && (
        <p>{review.skipped} proposed edits could not be rendered.</p>
      )}
      {review.changes.map((c) => {
        const i = c.spread,
          page = pages[i];
        if (focus && focus.i !== i) return null;
        return (
          <article key={i}>
            <div className="row">
              <strong>
                Pages {2 * i + 1}–{2 * i + 2} · {page.heading}
              </strong>
              <label>
                <input
                  type="checkbox"
                  checked={included.includes(i)}
                  onChange={(e) =>
                    setIncluded(
                      e.target.checked
                        ? [...included, i]
                        : included.filter((n) => n !== i),
                    )
                  }
                />{" "}
                Include this edit
              </label>
            </div>
            <p>{c.critique}</p>
            {focus && (
              <div className="row">
                <button onClick={() => zoom(null)}>← Compare</button>
                <button onClick={() => zoom({ i, n: 1 - focus.n })}>
                  {focus.n ? "Show original" : "Show revision"}
                </button>
              </div>
            )}
            <div className={"boards" + (focus ? " enlarged" : "")}>
              {[choices[i] || page.scene, c.scene].map((scene, n) =>
                focus && focus.n !== n ? null : (
                  <div key={n}>
                    <small>{n ? "PROPOSED" : "ORIGINAL"}</small>
                    <button
                      className="boardImage"
                      aria-label={
                        (n ? "Proposed" : "Original") + " spread " + (i + 1)
                      }
                      onClick={() => zoom(focus ? null : { i, n })}
                    >
                      <Scene scene={scene} page={page} title={page.heading} />
                    </button>
                  </div>
                ),
              )}
            </div>
            {(!c.after || c.after.issues.length > 0) && (
              <p>
                {c.after
                  ? c.after.issues.join(" ")
                  : "Could not measure the revised proof."}
              </p>
            )}
            <details>
              <summary>Layout changes & text checks</summary>
              <p>
                {c.adjustments
                  .map(
                    (a) =>
                      "Layer " +
                      (a.layer + 1) +
                      " · " +
                      a.property +
                      " → " +
                      a.value,
                  )
                  .join(" / ")}
              </p>
              {[c.before, c.after].map(
                (report, j) =>
                  report && (
                    <p key={j}>
                      <b>{j ? "Proposed" : "Original"}</b> ·{" "}
                      {report.metrics
                        .map(
                          (m) =>
                            m.kind +
                            " " +
                            m.size +
                            " px, " +
                            m.ratio +
                            "× contrast" +
                            (m.overflow ? " (overflow)" : ""),
                        )
                        .join(" · ")}
                    </p>
                  ),
              )}
            </details>
          </article>
        );
      })}
      <details>
        <summary>
          Review details · ${review.estimate.toFixed(4)} estimated
        </summary>
        <p>
          {review.model} · {review.input} input and {review.output} output
          tokens
        </p>
        {request}
      </details>
    </section>
  );
}
