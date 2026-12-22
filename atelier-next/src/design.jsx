import { Artboard } from "./Artboard.jsx";
import { Lettering } from "./Lettering.jsx";
import React from "react";

// Units are percentages of spread width and height. Type uses spread width.
function box(kind, x, y, w, h, color, props = {}) {
  return { kind, x, y, w, h, color, ...props };
}
const type = (kind, x, y, w, h, size, color, font = "sans", props = {}) =>
  box(kind, x, y, w, h, color, { font, size, ...props });
const photo = (...rect) => box("photo", ...rect);
const label = (text, x, y, w, color) =>
  type("label", x, y, w, 3, 1, color, "sans", { label: text });
export function directions(page, i) {
  const white = "#fdf8ea",
    ink = "#191c1f",
    red = "#fc4b21",
    number = String(i + 1).padStart(2, "0");
  const image = !!page.img;
  return [
    {
      name: "After dark",
      reason: "A panoramic crop with a low horizon and a quiet column of type.",
      paper: "#16232e",
      layers: [
        ...(image
          ? [photo(0, 0, 100, 100)]
          : [box("circle", 36, 6, 59, 88, red)]),
        box("block", 0, 0, 100, 100, "#000914", { opacity: 0.2 }),
        box("block", 0, 0, 47, 100, "#0b141c", { opacity: 0.8 }),
        label("Nº  " + number, 4, 6, 30, white),
        box("rule", 4, 12, 39, 0.15, white),
        type("title", 4, 16, 39, 36, 15, white, "poster"),
        type("body", 4, 55, 37, 39, 1.85, white),
        box("circle", 89, 84, 6, 9, red),
      ],
    },
    {
      name: "Field notes",
      reason:
        "An inset photograph, numbered plate and generous margins give the story room.",
      paper: "#ebeadf",
      layers: [
        box("block", 0, 0, 1.2, 100, "#30503c"),
        label("PLATE  /  " + number, 5, 6, 40, ink),
        box("rule", 5, 12, 90, 0.17, ink),
        type("title", 5, 16, 40, 32, 12, "#274231", "serif"),
        type("body", 5, 55, 36, 39, 1.9, ink),
        ...(image
          ? [photo(53, 17, 42, 73)]
          : [box("circle", 53, 20, 42, 63, "#274231")]),
        type("label", 53, 92, 42, 4, 1.2, ink, "sans", {
          label: number,
          align: "right",
        }),
        box("circle", 41, 5, 2.8, 4.2, "#274231"),
      ],
    },
    {
      name: "Offset",
      reason:
        "Condensed type balances a full-page photograph. A vermilion strip anchors the folio.",
      paper: "#ff542b",
      layers: [
        box("block", 50, 0, 50, 100, "#faf4e7"),
        ...(image
          ? [photo(0, 0, 50, 100)]
          : [box("circle", 4, 18, 42, 63, ink)]),
        type("title", 54, 6, 42, 32, 16, ink, "poster"),
        box("rule", 54, 41, 42, 0.45, ink),
        type("body", 54, 45, 41, 36, 1.85, ink),
        box("block", 50, 84, 50, 16, red),
        type("label", 54, 85, 40, 13, 6, ink, "poster", {
          label: number,
          align: "right",
        }),
        box("circle", 54, 89, 4, 6, ink),
        box("circle", 57, 89, 4, 6, white),
      ],
    },
  ];
}
const fonts = {
  serif: '"DM Serif Display"',
  sans: '"DM Sans Variable"',
  poster: "Anton",
};
const measure = document.createElement("canvas").getContext("2d");
function fit(text, l) {
  // Measure on a virtual 1500 x 1000 spread, independent of preview zoom.
  const width = l.w * 14.65,
    height = l.h * (l.font === "poster" ? 8.6 : 9.75);
  const leading = l.leading ?? (l.kind === "body" ? 1.33 : 1.13);
  const words = text.split(/\s+/);
  let size = l.size * 15;
  for (let n = 0; n < 80; n++) {
    measure.font =
      (l.font === "sans" ? l.weight || 400 : 400) +
      " " +
      size +
      "px " +
      fonts[l.font];
    const widthOf = (value) =>
      measure.measureText(value).width +
      (l.tracking || 0) * size * Array.from(value).length;
    let line = "",
      count = 1,
      ok = true;
    for (const word of words) {
      if (widthOf(word) > width) {
        ok = false;
        break;
      }
      if (widthOf(line + " " + word) > width && line) {
        count++;
        line = word;
      } else line = line ? line + " " + word : word;
    }
    if (ok && count * size * leading <= height) break;
    size *= 0.95;
  }
  return { fontSize: size / 15 + "cqw", lineHeight: leading };
}
// Each frame consumes source words, never generated replacement copy.
// Single-word headings can be spaced letter by letter without splitting a grapheme.
export function distribute(text, layer) {
  const source = text.trim();
  const letters = layer.kind === "title" && !/\s/.test(source);
  const units = letters
    ? Array.from(
        new Intl.Segmenter(undefined, { granularity: "grapheme" }).segment(
          source,
        ),
        (s) => s.segment,
      )
    : source.split(/\s+/);
  const count = Math.min(units.length, layer.runs.length);
  let start = 0;
  return layer.runs.slice(0, count).map((r, i) => {
    const end =
      i === count - 1
        ? units.length
        : Math.min(start + r.take, units.length - (count - 1 - i));
    const part = units.slice(start, end).join(letters ? "" : " ");
    start = end;
    return part;
  });
}

function typeFrames(layer, n, text, page) {
  return distribute(text, layer).map((part, j) => {
    const r = layer.runs[j],
      turned = r.turn !== "flat";
    if (r.art)
      return (
        <Lettering
          key={j}
          run={r}
          text={part}
          layer={n}
          index={j}
          page={page}
          font={fonts[r.font]}
        />
      );
    const w = turned ? r.h / 1.5 : r.w,
      h = turned ? r.w * 1.5 : r.h;
    const style = {
      left: r.x + (r.w - w) / 2 + "%",
      top: r.y + (r.h - h) / 2 + "%",
      width: w + "%",
      height: h + "%",
      transform: turned
        ? "rotate(" + (r.turn === "up" ? -90 : 90) + "deg)"
        : undefined,
      color: r.color,
      fontFamily: fonts[r.font],
      fontWeight: r.font === "sans" ? r.weight : 400,
      letterSpacing: r.tracking + "em",
      textAlign: r.align,
      ...fit(part, { ...r, w, h, kind: layer.kind }),
    };
    return (
      <div
        key={j}
        data-kind={layer.kind}
        data-layer={n}
        data-run={j}
        style={style}
      >
        {part}
      </div>
    );
  });
}
export function Scene(props) {
  return props.scene.directed ? (
    <Artboard scene={props.scene} />
  ) : (
    <ClassicScene {...props} />
  );
}
function ClassicScene({ scene, page, title }) {
  const [, refresh] = React.useState(0);
  React.useEffect(() => {
    let live = true;
    Promise.all(
      Object.values(fonts).map((f) => document.fonts.load("24px " + f)),
    )
      .then(() => document.fonts.ready)
      .then(() => {
        if (live) refresh(1);
      });
    return () => {
      live = false;
    };
  }, []);
  return (
    <div className="spread scene" style={{ background: scene.paper }}>
      {scene.layers.map((l, n) => {
        if (l.runs)
          return typeFrames(l, n, l.kind === "title" ? title : page.text, page);
        const pos = {
          left: l.x + "%",
          top: l.y + "%",
          width: l.w + "%",
          height: l.h + "%",
          opacity: l.opacity,
        };
        if (l.kind === "path")
          return (
            <svg
              key={n}
              style={pos}
              viewBox="0 0 100 100"
              preserveAspectRatio="none"
              aria-hidden="true"
            >
              <path
                d={l.d}
                fill={l.filled ? l.color : "none"}
                stroke={l.color}
                strokeWidth={l.stroke}
                strokeLinejoin="round"
                strokeLinecap="round"
              />
            </svg>
          );
        const image = l.kind === "second" ? page.second : page.img;
        if (l.kind === "photo" || l.kind === "second")
          return image && l.zoom ? (
            <div
              key={n}
              style={{
                ...pos,
                clipPath: l.contour
                  ? "polygon(" +
                    l.contour.map(([x, y]) => x + "% " + y + "%").join(",") +
                    ")"
                  : undefined,
                maskImage:
                  l.fade && l.fade !== "none"
                    ? `linear-gradient(to ${l.fade}, black ${100 - l.feather}%, rgba(0,0,0,.85) ${100 - l.feather * 0.75}%, rgba(0,0,0,.15) ${100 - l.feather * 0.25}%, transparent)`
                    : undefined,
              }}
            >
              <img
                alt={image.name}
                src={image.url}
                style={{
                  display: "block",
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  objectPosition:
                    (l.focusX ?? 50) + "% " + (l.focusY ?? 50) + "%",
                  transform: "scale(" + l.zoom + ")",
                  transformOrigin: l.anchorX + "% " + l.anchorY + "%",
                }}
              />
            </div>
          ) : image ? (
            <img key={n} style={pos} src={image.url} alt={image.name} />
          ) : null;
        if (["block", "circle", "rule"].includes(l.kind))
          return (
            <i
              key={n}
              style={{
                ...pos,
                background: l.color,
                borderRadius: l.kind === "circle" ? "50%" : 0,
              }}
            />
          );
        let text = { title, body: page.text, label: l.label }[l.kind] || "";
        if (l.font === "poster") text = text.toUpperCase();
        return (
          <div
            key={n}
            data-kind={l.kind}
            data-layer={n}
            style={{
              ...pos,
              color: l.color,
              fontFamily: fonts[l.font],
              textAlign: l.align || "left",
              ...fit(text, l),
            }}
          >
            {text}
          </div>
        );
      })}
    </div>
  );
}
export function shortlist(refs, pins, page) {
  const words = (page.text || "").toLowerCase().split(/\W+/);
  const rank = (r) =>
    pins.includes(r.id)
      ? 100 - pins.indexOf(r.id)
      : r.tags.reduce(
          (s, t) =>
            s +
            (words.includes(t) ? 4 : 0) +
            (t === (page.img ? "photography" : "typography") ? 2 : 0),
          0,
        );
  const pool = [...refs].sort((a, b) => rank(b) - rank(a));
  const result = [];
  for (const r of pool)
    if (
      pins.includes(r.id) ||
      !result.some((p) => p.publication === r.publication)
    )
      result.push(r);
  return result.slice(0, 3);
}

// Ticket-like opening and alternating photographic diptychs.
export function essay(page, i) {
  const orange = "#ff562f",
    cream = "#fff4da",
    blue = "#052d3a";
  const num = String(i + 1).padStart(2, "0");
  const stripes = Array.from({ length: 22 }, (_, n) =>
    box("block", 4 + n * 0.49, 88, n % 3 === 0 ? 0.31 : 0.14, 6, cream),
  );
  if (i === 0)
    return {
      name: "Day pass",
      paper: blue,
      layers: [
        photo(50, 0, 50, 100),
        label("ADMIT ONE", 4, 6, 30, cream),
        label("01    /    01", 37, 6, 10, cream),
        box("rule", 4, 12, 42, 0.2, cream),
        type("title", 4, 18, 42, 44, 14, cream, "poster"),
        type("body", 4, 64, 38, 17, 2.5, cream, "serif"),
        box("block", 0, 84, 50, 16, orange),
        ...stripes,
        type("label", 27, 88, 19, 7, 2.5, cream, "poster", {
          label: "Nº  01",
          align: "right",
        }),
      ],
    };
  if (!page.second) return directions(page, i)[1];
  const right = box("second", 50, 0, 50, 43);
  if (i % 2)
    return {
      name: "Contact sheet",
      paper: cream,
      layers: [
        photo(0, 0, 50, 43),
        right,
        label("PHOTO DIARY", 4, 50, 30, blue),
        box("rule", 4, 56, 42, 0.2, blue),
        type("title", 4, 59, 40, 39, 22, orange, "poster"),
        type("body", 54, 53, 41, 41, 2.25, blue, "serif"),
        box("circle", 42, 49, 2.5, 3.75, orange),
      ],
    };
  return {
    name: "Splash",
    paper: blue,
    layers: [
      type("title", 4, 5, 40, 43, 22, cream, "poster"),
      box("circle", 39, 8, 6, 9, orange),
      type("body", 54, 7, 41, 41, 4.8, cream, "serif"),
      photo(0, 55, 50, 45),
      box("second", 50, 55, 50, 45),
      box("block", 0, 51, 100, 4, orange),
    ],
  };
}
export function pairDirections(page, i) {
  const scenes = directions(page, i);
  scenes[0].layers.splice(
    0,
    1,
    photo(47, 0, 53, 50),
    box("second", 47, 50, 53, 50),
  );
  scenes[0].layers.pop();
  scenes[0].reason =
    "Two widescreen photographs stacked against a midnight field.";
  scenes[1].layers.splice(
    5,
    1,
    photo(53, 16, 42, 35),
    box("second", 53, 53, 42, 35),
  );
  scenes[2].layers.splice(
    1,
    1,
    photo(0, 0, 50, 50),
    box("second", 0, 50, 50, 50),
  );
  scenes[2].reason = "Stacked frames with a bold typographic counterpoint.";
  return scenes;
}

// A local vector study. Every curve is printed from the same path used in preview.
export function trajectory(page, i) {
  const coral = "#ff5939",
    blue = "#091e35",
    cream = "#fff4df";
  const curve = (d, color, stroke = 0.2, opacity = 1, filled = false) => ({
    kind: "path",
    x: 0,
    y: 0,
    w: 100,
    h: 100,
    d,
    color,
    stroke,
    opacity,
    filled,
  });
  const plate = String(i + 1).padStart(2, "0");
  const arcs = Array.from({ length: 6 }, (_, j) =>
    curve(
      "M -5 " +
        (83 + j * 2.4) +
        " C 30 " +
        (53 + j * 2.4) +
        " 72 " +
        (82 + j * 2.4) +
        " 107 " +
        (14 + j * 6),
      j === 0 ? coral : cream,
      j === 0 ? 0.32 : 0.11,
      j === 0 ? 1 : 0.65,
    ),
  );
  return {
    name: "Flight path",
    reason:
      "Fine orbital curves cross the fold and connect a large display word to the photograph.",
    paper: blue,
    layers: [
      ...(page.img
        ? [photo(50, 0, 50, 100)]
        : [box("circle", 55, 12, 56, 84, coral)]),
      box("block", 0, 0, 50, 100, blue),
      label("FIG.  " + plate, 4, 5, 18, cream),
      box("rule", 13, 6.2, 33, 0.12, cream),
      type("title", 3.6, 13, 43, 29, 16, cream, "poster"),
      type("body", 4, 44, 37, 22, 1.64, cream),
      ...arcs,
      box("circle", 32, 65.6, 3, 4.5, coral),
      curve("M 42 90 L 46 84 M 42 84 L 46 84 L 46 90", cream, 0.3),
      label(plate + "    /    SERIES", 4, 92, 28, cream),
    ],
  };
}
