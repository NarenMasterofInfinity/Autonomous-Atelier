import React, { useState } from "react";
import { Scene } from "./design.jsx";

export function RedesignRequest({ pages, service, start }) {
  const [target, select] = useState(""),
    [note, write] = useState(""),
    [typography, setType] = useState(false);
  if (!service?.redesign || !service.model) return null;
  const cost = (
    (service.outputRate * (typography ? 6400 : 4800)) /
    1e6
  ).toFixed(3);
  return (
    <details className="rethink">
      <summary>Rethink a spread</summary>
      <div className="brief">
        <select
          value={target}
          aria-label="Spread to redesign"
          onChange={(e) => select(e.target.value)}
        >
          <option value="">Let the editor choose</option>
          {pages.map((p, i) => (
            <option key={i} value={i}>
              Pages {i * 2 + 1}–{i * 2 + 2} · {p.heading}
            </option>
          ))}
        </select>
        <input
          aria-label="Redesign brief"
          value={note}
          onChange={(e) => write(e.target.value)}
          maxLength={360}
          placeholder="Optional brief, e.g. give the ending more space"
        />
        <label className="typeLead">
          <input
            type="checkbox"
            checked={typography}
            onChange={(e) => setType(e.target.checked)}
          />
          Lead with typography
        </label>
        <button
          className="solid"
          onClick={() =>
            start({
              typography,
              target: target === "" ? null : Number(target),
              note,
            })
          }
        >
          Design alternatives
        </button>
        <small>
          Request two new layouts. Sends the rendered book, layout data, brief
          and{" "}
          {target === ""
            ? "all source previews and copy"
            : "this spread’s source previews and copy"}{" "}
          to OpenAI · {service.model} · up to ${cost} for output plus input per
          request.
        </small>
      </div>
    </details>
  );
}

export function Composition({ review, pages, choices, save, request }) {
  const [pick, select] = useState(0),
    [focus, inspect] = useState(false);
  const i = review.spread;
  const current = (j) => choices[j] || pages[j].scene;
  const options = [
    { scene: current(i), after: review.before },
    ...review.options,
  ];
  const label = (n) => (n ? options[n].scene.name : "Original");
  const page = pages[i];
  function preview(n) {
    return (
      <button
        className="boardImage"
        aria-label={"Inspect " + label(n)}
        onClick={() => {
          select(n);
          inspect(!focus);
        }}
      >
        <Scene page={page} scene={options[n].scene} title={page.heading} />
      </button>
    );
  }
  return (
    <section className="artReview composition">
      <div className="boardIntro">
        <div>
          <small>
            PAGES {2 * i + 1}–{2 * i + 2} ·{" "}
            {review.typography ? "TYPOGRAPHY" : "NEW COMPOSITIONS"}
          </small>
          <h2>{page.heading}</h2>
          <p>{review.assessment}</p>
        </div>
        <button
          className="solid"
          disabled={!pick}
          onClick={() => save([i], pick - 1)}
        >
          Save new edition
        </button>
      </div>
      {focus ? (
        <>
          <div className="row">
            <button onClick={() => inspect(false)}>← Compare all</button>
            <div className="controls">
              {options.map((o, n) => (
                <button
                  key={n}
                  aria-pressed={pick === n}
                  onClick={() => select(n)}
                >
                  {label(n)}
                </button>
              ))}
            </div>
          </div>
          <div className="largeScene">
            {preview(pick)}
            <p>{options[pick].scene.reason}</p>
          </div>
        </>
      ) : (
        <div className="boards">
          {options.map((o, n) => (
            <div key={n}>
              {preview(n)}
              <button
                className="choice"
                aria-pressed={pick === n}
                onClick={() => select(n)}
              >
                {pick === n ? "✓ " : ""}
                {label(n)}
              </button>
              <p>{o.scene.reason}</p>
              {!o.after || o.after.issues.length > 0 ? (
                <small>
                  {o.after?.issues.join(" ") || "Text checks unavailable"}
                </small>
              ) : null}
            </div>
          ))}
        </div>
      )}
      {pages.length > 1 && (
        <>
          <small>IN SEQUENCE</small>
          <div className="sequence">
            {pages.map((p, j) => (
              <div key={j} className={j === i ? "subject" : ""}>
                <Scene
                  page={p}
                  title={p.heading}
                  scene={j === i ? options[pick].scene : current(j)}
                />
              </div>
            ))}
          </div>
        </>
      )}
      <details>
        <summary>
          Text checks & review cost · ${review.estimate.toFixed(4)} estimated
        </summary>
        {options.map((o, n) => (
          <p key={n}>
            <b>{label(n)}</b> ·{" "}
            {o.after?.metrics
              .map(
                (m) => m.kind + " " + m.size + " px, " + m.ratio + "× contrast",
              )
              .join(" · ") || "No measurements"}
          </p>
        ))}
        <small>
          {review.model} · {review.input} input and {review.output} output
          tokens
        </small>
      </details>
      {request}
    </section>
  );
}
