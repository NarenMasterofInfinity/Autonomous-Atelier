import { Writing, initialMode, Draft } from "./Writing.jsx";
import React, { useState } from "react";
import { Scene } from "./design.jsx";
import { Sparkles } from "lucide-react";

export function Explore({
  book,
  trial,
  example,
  refs,
  service,
  busy,
  build,
  finish,
  judge,
  ready,
}) {
  const [writing, setWriting] = useState(
    () => trial?.writing || initialMode(book),
  );
  const [note, write] = useState(""),
    [focus, inspect] = useState(null),
    [choice, pick] = useState(null);
  const decision = React.useRef(null);
  React.useEffect(() => {
    if (choice !== null && !focus)
      decision.current?.scrollIntoView({ block: "nearest" });
  }, [choice, focus]);
  const live = service?.model && service.explore;
  const remaining = trial
    ? trial.beats.length - trial.directions[0].scenes.length
    : 0;
  const free = choice !== null && ready(choice);
  const estimate = (n) => "$" + ((service.outputRate * n) / 1e6).toFixed(3);
  const valid =
    (book.story.trim() || book.photos.length) &&
    book.photos.length <= 16 &&
    book.story.trim().length <= 3600;
  const configure = live ? (
    <div className="brief">
      <Writing mode={writing} change={setWriting} />
      <input
        aria-label="Creative brief"
        value={note}
        maxLength={360}
        placeholder="Optional direction, e.g. Swiss typography and hand-drawn orbits"
        onChange={(e) => write(e.target.value)}
      />
      <div className="refRow">
        {refs.map((r) => (
          <img
            key={r.id}
            alt={r.title}
            title={r.title}
            src={"/api/references/" + r.id}
          />
        ))}
      </div>
      <button
        className="solid"
        disabled={!!busy || !valid}
        onClick={() => {
          pick(null);
          inspect(null);
          build({ note, writing });
        }}
      >
        <Sparkles />
        Generate directions
      </button>
      <small>
        {valid ? (
          <>
            Sends your brief, story, {book.photos.length} photo previews and{" "}
            {refs.length} references to OpenAI · {service.model} · up to{" "}
            {estimate(10000)} for output plus input per request.
          </>
        ) : (
          "Add a story or photos. Use up to 3,600 characters and 16 photos."
        )}
      </small>
    </div>
  ) : (
    <p>Start the studio with an API key to generate new directions.</p>
  );
  function proof(i, j) {
    const b = trial.beats[j],
      d = trial.directions[i];
    return (
      <button
        key={j}
        className="boardImage"
        aria-label={
          focus
            ? "Back to comparison"
            : "Inspect " + d.name + " spread " + (j + 1)
        }
        onClick={() => inspect(focus ? null : [i, j])}
      >
        <Scene
          title={b.heading}
          page={{
            text: b.text,
            img: book.photos[b.photos[0]],
            second: book.photos[b.photos[1]],
          }}
          scene={d.scenes[j]}
        />
      </button>
    );
  }
  const select = (i) => (
    <button
      disabled={!!busy}
      className="pick"
      aria-pressed={choice === i}
      onClick={() => {
        pick(i);
        inspect(null);
      }}
    >
      {choice === i ? "✓ Selected" : "Choose"} {trial.directions[i].name}
    </button>
  );
  return (
    <div className="explore">
      {busy && (
        <p role="status">Working… You can resume this version from Books.</p>
      )}
      {!trial ? (
        <>
          <p>
            Compare three visual directions using the same opening and interior.
            Choose one to carry through the book.
          </p>
          {configure}
        </>
      ) : (
        <>
          {focus ? (
            <>
              <div className="row">
                <button onClick={() => inspect(null)}>← All directions</button>
                <div className="controls">
                  {trial.directions.map((d, i) => (
                    <button
                      key={i}
                      aria-pressed={focus[0] === i}
                      onClick={() => inspect([i, focus[1]])}
                    >
                      {d.name}
                    </button>
                  ))}
                </div>
              </div>
              <div className="inspect">
                {proof(...focus)}
                <div className="row">
                  {trial.directions[0].scenes.map((_, j) => (
                    <button
                      key={j}
                      aria-pressed={j === focus[1]}
                      onClick={() => inspect([focus[0], j])}
                    >
                      {j ? "Interior" : "Opening"}
                    </button>
                  ))}
                  {select(focus[0])}
                </div>
                <p>{trial.directions[focus[0]].scenes[focus[1]].reason}</p>
              </div>
            </>
          ) : (
            <>
              <div className="row lead">
                <span>
                  {example ? "Orbit sample · " : ""}Same story, different
                  directions. Click a spread to inspect it.
                </span>
                {live && (
                  <button
                    onClick={(e) => {
                      const el = e.currentTarget
                        .closest(".explore")
                        .querySelector("details.new");
                      el.open = true;
                      el.querySelector("input").focus();
                    }}
                  >
                    New directions ↗
                  </button>
                )}
              </div>
              <Draft book={book} trial={trial} />
              {trial.verdict ? (
                <div className="recommend">
                  <strong>
                    Editor’s pick ·{" "}
                    {trial.directions[trial.verdict.selected].name}
                  </strong>
                  <span>{trial.verdict.reason}</span>
                </div>
              ) : (
                live &&
                service.judge && (
                  <details className="judge">
                    <summary>Ask for an editor’s pick</summary>
                    <div className="row">
                      <small>
                        Compare the rendered spreads anonymously in one OpenAI
                        call · up to {estimate(2000)} for output plus input per
                        request.
                      </small>
                      <button
                        className="solid"
                        onClick={judge}
                        disabled={!!busy}
                      >
                        Compare proofs
                      </button>
                    </div>
                  </details>
                )
              )}
              <div className="concepts">
                {trial.directions.map((d, i) => (
                  <article key={i}>
                    <div className="row">
                      <small>0{i + 1}</small>
                      <strong>{d.name}</strong>
                      <div className="palette">
                        {[
                          ...new Set(
                            d.scenes.flatMap((s) => [
                              s.paper,
                              ...s.layers
                                .filter(
                                  (l) => !["photo", "second"].includes(l.kind),
                                )
                                .flatMap((l) =>
                                  l.runs
                                    ? l.runs.map((r) => r.color)
                                    : [l.color],
                                ),
                            ]),
                          ),
                        ]
                          .slice(0, 4)
                          .map((c) => (
                            <i key={c} style={{ background: c }} />
                          ))}
                      </div>
                    </div>
                    {d.scenes.map((_, j) => proof(i, j))}
                    {select(i)}
                    {trial.verdict && (
                      <details>
                        <summary>Editor’s notes</summary>
                        <p>{trial.verdict.observations[i].strength}</p>
                        <p>{trial.verdict.observations[i].weakness}</p>
                      </details>
                    )}
                  </article>
                ))}
              </div>
              {choice !== null && (
                <div ref={decision} className="decision row">
                  <div>
                    <strong>{trial.directions[choice].name}</strong>
                    <p>{trial.directions[choice].language}</p>
                    <small>
                      {free ? (
                        "Complete edition ready · No new call"
                      ) : live ? (
                        <>
                          Keep the previews and design {remaining} more{" "}
                          {remaining === 1 ? "spread" : "spreads"}. Sends
                          proofs, remaining copy and photo previews to OpenAI ·
                          up to{" "}
                          {estimate(Math.min(9000, 1600 + 1200 * remaining))}{" "}
                          for output plus input per request.
                        </>
                      ) : (
                        "Open the connected studio to finish this direction."
                      )}
                    </small>
                  </div>
                  {(live || free) && (
                    <button
                      disabled={!!busy}
                      className="solid"
                      onClick={() => finish(choice)}
                    >
                      {free ? "Preview book" : "Finish book"}
                    </button>
                  )}
                </div>
              )}
              <details>
                <summary>Design notes & generation details</summary>
                {trial.directions.map((d, i) => (
                  <p key={i}>
                    <b>{d.name}</b> · {d.language}
                  </p>
                ))}
                {trial.verdict && (
                  <p>
                    Visual comparison · {trial.verdict.model} · $
                    {trial.verdict.estimate.toFixed(4)} estimated separately
                  </p>
                )}
                <small>
                  {trial.model} · {trial.input} input and {trial.output} output
                  tokens · ${trial.estimate.toFixed(4)} estimated · References{" "}
                  {trial.references.join(", ") || "none"}
                </small>
              </details>
              {live && (
                <details className="new">
                  <summary>Generate new directions</summary>
                  {configure}
                </details>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
