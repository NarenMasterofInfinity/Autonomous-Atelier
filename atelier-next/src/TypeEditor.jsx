import { plainArt, canDraw } from "./Lettering.jsx";
import React, { useState, useRef } from "react";
import { Scene, distribute } from "./design.jsx";

const clamp = (n, min, max) =>
  Math.min(max, Math.max(min, Math.round(n * 100) / 100));
function editable(layer) {
  if (layer.runs) return layer;
  const { kind, x, y, w, h, font, color, size, align = "left" } = layer;
  return {
    kind,
    runs: [
      {
        take: 1,
        x,
        y,
        w,
        h,
        font,
        color,
        size,
        align,
        turn: "flat",
        weight: 400,
        tracking: 0,
        leading: kind === "body" ? 1.33 : 1.13,
      },
    ],
  };
}
export function TypeEditor({ source, page, title, save, back, busy }) {
  const [scene, set] = useState(source),
    [kind, pick] = useState("title"),
    [j, focus] = useState(0);
  const drag = useRef(null);
  const [trace, tracing] = useState(false);
  const text = kind === "title" ? title : page.text;
  const index = scene.layers.findIndex((l) => l.kind === kind);
  const layer = editable(scene.layers[index]);
  const parts = distribute(text, layer);
  const runs = layer.runs.slice(0, parts.length);
  const r = runs[j];
  const art = r.art || plainArt;
  function adjust(props) {
    change({ art: { ...art, ...props } });
  }
  function point(e) {
    const box = e.currentTarget.getBoundingClientRect();
    return {
      x: clamp((100 * (e.clientX - box.left)) / box.width, 0, 100),
      y: clamp((100 * (e.clientY - box.top)) / box.height, 0, 100),
    };
  }
  function traceStart(e) {
    const vertex = e.target.dataset.vertex;
    if (vertex == null && art.cutout.length >= 96) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = {
      vertex: vertex == null ? art.cutout.length : Number(vertex),
    };
    if (vertex == null) adjust({ cutout: [...art.cutout, point(e)] });
  }
  function traceMove(e) {
    if (!e.currentTarget.hasPointerCapture(e.pointerId)) return;
    const cutout = [...art.cutout];
    cutout[drag.current.vertex] = point(e);
    adjust({ cutout });
  }
  const letters = kind === "title" && !/\s/.test(text.trim());
  const units = letters
    ? Array.from(new Intl.Segmenter().segment(parts[j]), (s) => s.segment)
    : parts[j].split(/\s+/);
  function replace(next) {
    set({
      ...scene,
      layers: scene.layers.map((l, k) =>
        k === index ? { kind, runs: next } : l,
      ),
    });
  }
  function change(props) {
    replace(runs.map((v, k) => (k === j ? { ...v, ...props } : v)));
  }
  function split(at) {
    const h = r.h / 2,
      next = runs.slice();
    next.splice(
      j,
      1,
      { ...r, take: at, h },
      { ...r, take: units.length - at, h, y: r.y + h },
    );
    replace(next);
    focus(j + 1);
  }
  function join() {
    const a = runs[j - 1],
      x = Math.min(a.x, r.x),
      y = Math.min(a.y, r.y);
    const next = runs.slice();
    next.splice(j - 1, 2, {
      ...a,
      take: Math.min(500, a.take + r.take),
      x,
      y,
      w: Math.max(a.x + a.w, r.x + r.w) - x,
      h: Math.max(a.y + a.h, r.y + r.h) - y,
    });
    replace(next);
    focus(j - 1);
  }
  function pointer(e) {
    const b = e.currentTarget.parentElement.getBoundingClientRect();
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = {
      resize: e.target.tagName === "I",
      px: e.clientX,
      py: e.clientY,
      b,
      r,
    };
  }
  function move(e) {
    if (!e.currentTarget.hasPointerCapture(e.pointerId) || !drag.current)
      return;
    const { resize, px, py, b, r: a } = drag.current;
    const dx = ((e.clientX - px) * 100) / b.width,
      dy = ((e.clientY - py) * 100) / b.height;
    change(
      resize
        ? { w: clamp(a.w + dx, 1, 100 - a.x), h: clamp(a.h + dy, 1, 100 - a.y) }
        : {
            x: clamp(a.x + dx, 0, 100 - a.w),
            y: clamp(a.y + dy, 0, 100 - a.h),
          },
    );
  }
  function slider(label, key, min, max, step, state = r, update = change) {
    return (
      <label>
        <span className="row">
          {label}
          <span className="value">{+state[key].toFixed(3)}</span>
        </span>
        <input
          aria-label={label}
          type="range"
          min={min}
          max={max}
          step={step}
          value={state[key]}
          onChange={(e) => update({ [key]: +e.target.value })}
        />
      </label>
    );
  }
  return (
    <div className="typeEditor">
      <div>
        <div className="typeCanvas">
          <Scene scene={scene} page={page} title={title} />
          {trace ? (
            <svg
              className="trace"
              viewBox="0 0 1500 1000"
              onPointerDown={traceStart}
              onPointerMove={traceMove}
            >
              <polygon
                points={art.cutout
                  .map((p) => p.x * 15 + "," + p.y * 10)
                  .join(" ")}
                fill="#ed562326"
                stroke="#ff7144"
                strokeWidth="2"
              />
              {art.cutout.map((p, i) => (
                <circle
                  key={i}
                  data-vertex={i}
                  cx={p.x * 15}
                  cy={p.y * 10}
                  r={9}
                  fill="white"
                  stroke="#ed5623"
                  strokeWidth={3}
                />
              ))}
            </svg>
          ) : (
            <div
              className="typeBox"
              onPointerDown={pointer}
              onPointerMove={move}
              style={{
                left: r.x + "%",
                top: r.y + "%",
                width: r.w + "%",
                height: r.h + "%",
              }}
            >
              <i />
            </div>
          )}
        </div>
        <div className="row">
          <button onClick={back}>← Back</button>
          {trace ? (
            <>
              <small>Tap around the subject · Drag a point to refine</small>
              <button
                onClick={() => adjust({ cutout: art.cutout.slice(0, -1) })}
              >
                Undo point
              </button>
              <button onClick={() => adjust({ cutout: [] })}>
                Clear outline
              </button>
              <button className="solid" onClick={() => tracing(false)}>
                Done tracing
              </button>
            </>
          ) : (
            <small>Drag to place · Pull the corner to resize</small>
          )}
          <button
            disabled={scene === source}
            onClick={() => {
              tracing(false);
              set(source);
              focus(0);
            }}
          >
            Reset
          </button>
        </div>
      </div>
      <section>
        <div className="row">
          {["title", "body"].map(
            (k) =>
              scene.layers.some((l) => l.kind === k) &&
              (k === "title" || page.text) && (
                <button
                  key={k}
                  aria-pressed={kind === k}
                  onClick={() => {
                    tracing(false);
                    pick(k);
                    focus(0);
                  }}
                >
                  {k === "title" ? "Heading" : "Body"}
                </button>
              ),
          )}
          <input
            aria-label="Text color"
            type="color"
            value={r.color}
            onChange={(e) => change({ color: e.target.value })}
          />
        </div>
        <div className="parts">
          {parts.map((word, k) => (
            <button
              key={k}
              aria-pressed={k === j}
              onClick={() => {
                tracing(false);
                focus(k);
              }}
            >
              {word}
            </button>
          ))}
        </div>
        <div className="row">
          {units.length > 1 && runs.length < 10 && (
            <select
              aria-label="Break after"
              value=""
              onChange={(e) => split(+e.target.value)}
            >
              <option disabled value="">
                Break after…
              </option>
              {units.slice(0, -1).map((word, k) => (
                <option key={k} value={k + 1}>
                  {k + 1} · {word}
                </option>
              ))}
            </select>
          )}
          {j > 0 && <button onClick={join}>Join previous</button>}
        </div>
        <div className="row">
          <select
            aria-label="Typeface"
            value={r.font}
            onChange={(e) => change({ font: e.target.value })}
          >
            <option value="sans">DM Sans</option>
            <option value="poster">Anton</option>
            <option value="serif">DM Serif</option>
          </select>
          <select
            aria-label="Direction"
            value={r.turn}
            onChange={(e) => change({ turn: e.target.value })}
          >
            <option value="flat">Horizontal</option>
            <option value="up">Up ↑</option>
            <option value="down">Down ↓</option>
          </select>
        </div>
        <div className="row">
          {["left", "center", "right"].map((a) => (
            <button
              key={a}
              aria-pressed={r.align === a}
              onClick={() => change({ align: a })}
            >
              {a}
            </button>
          ))}
        </div>
        {kind === "title" && (
          <details className="letterTools" key={j} open={!!r.art}>
            <summary>Lettering & depth</summary>
            <div className="row">
              <select
                aria-label="Letter fill"
                value={art.ink}
                onChange={(e) => adjust({ ink: e.target.value })}
              >
                <option value="solid">Solid ink</option>
                {page.img && <option value="photo">Photo fill</option>}
                {page.second && <option value="second">Second photo</option>}
              </select>
              <button
                disabled={!canDraw(parts[j])}
                aria-pressed={art.drawn}
                onClick={() => adjust({ drawn: !art.drawn })}
              >
                Drawn caps
              </button>
            </div>
            {!canDraw(parts[j]) && (
              <small>Drawn caps support A–Z and digits.</small>
            )}
            {slider("Curve", "curve", -55, 55, 1, art, adjust)}
            {slider("Letter width", "width", 0.55, 1.65, 0.01, art, adjust)}
            <div className="row">
              {(page.img || page.second) && (
                <button aria-pressed={trace} onClick={() => tracing(!trace)}>
                  Trace subject
                </button>
              )}
              {r.art && (
                <button
                  onClick={() => {
                    tracing(false);
                    change({ art: undefined });
                  }}
                >
                  Clear effects
                </button>
              )}
            </div>
            <small>
              Display effects use one line. Check legibility in print.
            </small>
          </details>
        )}
        {slider("Size", "size", 0.7, 48, 0.1)}
        {slider("Tracking", "tracking", -0.075, 0.55, 0.005)}
        {!r.art && slider("Line spacing", "leading", 0.88, 1.8, 0.01)}
        {(r.font === "sans" || art.drawn) &&
          slider(art.drawn ? "Stroke" : "Weight", "weight", 200, 900, 1)}
        <small>Type scales down to fit its frame.</small>
        <button
          className="solid"
          disabled={busy || scene === source}
          onClick={() =>
            save({
              ...scene,
              name: "Custom typography",
              reason: "Hand-set type on " + source.name,
            })
          }
        >
          Use typography
        </button>
      </section>
    </div>
  );
}
