import React from "react";

const fonts = {
  editorial: "Newsreader",
  swash: "Newsreader",
  heavy: "Newsreader",
  serif: '"DM Serif Display"',
  italic: '"DM Serif Display"',
  poster: "Anton",
  sans: '"DM Sans Variable"',
  bold: '"DM Sans Variable"',
  light: '"DM Sans Variable"',
};
const metrics = document.createElement("canvas").getContext("2d");
const weight = (face) =>
  ({ bold: 850, light: 300, editorial: 300, swash: 400, heavy: 800 })[face] ||
  400;
const font = (f) =>
  (["italic", "swash"].includes(f) ? "italic " : "") +
  weight(f) +
  " 100px " +
  fonts[f];
function lettering(l, W, key, id) {
  const w = (l.w * W) / 100,
    h = l.h * 10;
  const x = (l.x * W) / 100,
    y = l.y * 10;
  metrics.font = font(l.face);
  const measure = (t) =>
    metrics.measureText(t).width / 100 +
    Math.max(0, Array.from(t).length - 1) * l.tracking;
  const paragraphs = l.text.trim().split("\n");
  const body = l.size <= 4.4 && l.text.length > 24;
  const bend = paragraphs.length === 1 && !body ? ((l.bend || 0) * h) / 100 : 0;
  const leading = body ? 1.28 : 1.02;
  function compose(size) {
    const lines = [];
    for (const p of paragraphs) {
      if (!body) {
        lines.push(p);
        continue;
      }
      let line = "";
      for (const word of p.split(/\s+/)) {
        const next = line ? line + " " + word : word;
        if (line && measure(next) * size > w * 0.98) {
          lines.push(line);
          line = word;
        } else line = next;
      }
      lines.push(line);
    }
    const readings = lines.map((t) => metrics.measureText(t || "M"));
    const ascent =
      Math.max(...readings.map((m) => m.actualBoundingBoxAscent)) / 100;
    const descent =
      Math.max(...readings.map((m) => m.actualBoundingBoxDescent)) / 100;
    return {
      lines,
      ascent,
      width: Math.max(...lines.map(measure)) * size,
      height: (ascent + descent + (lines.length - 1) * leading) * size,
    };
  }
  let lo = 0,
    hi = l.size * 10;
  for (let i = 0; i < 14; i++) {
    const size = (lo + hi) / 2,
      m = compose(size);
    if (
      m.height <= h - Math.abs(bend) &&
      m.width <= w * (["italic", "swash"].includes(l.face) ? 0.93 : 0.99)
    )
      lo = size;
    else hi = size;
  }
  const { lines, ascent } = compose(lo);
  const baseline = y + ascent * lo + Math.max(0, bend);
  const offset = { center: 0.5, right: 1, left: 0 }[l.align];
  return (
    <g
      key={key}
      transform={`rotate(${l.angle} ${x + w / 2} ${y + h / 2})`}
      fontFamily={fonts[l.face]}
      fontStyle={["italic", "swash"].includes(l.face) ? "italic" : "normal"}
      fontWeight={weight(l.face)}
      fontSize={lo}
      letterSpacing={l.tracking * lo}
      fill={l.url ? `url(#${id}-ink)` : l.outline ? "none" : l.color}
      stroke={l.outline ? l.color : "none"}
      strokeWidth={lo * 0.015}
    >
      <defs>
        {l.url && (
          <pattern
            id={id + "-ink"}
            patternUnits="userSpaceOnUse"
            x={x}
            y={y}
            width={w}
            height={h}
            viewBox={`0 0 ${w} ${h}`}
          >
            <image
              href={l.url}
              width={w}
              height={h}
              preserveAspectRatio="xMidYMid slice"
            />
          </pattern>
        )}
        {!!bend && (
          <path
            id={id + "-arc"}
            d={`M ${x} ${baseline} q ${w / 2} ${-2 * bend} ${w} 0`}
          />
        )}
      </defs>
      {bend ? (
        <text textAnchor={["start", "middle", "end"][offset * 2]}>
          <textPath href={"#" + id + "-arc"} startOffset={offset * 100 + "%"}>
            {lines[0]}
          </textPath>
        </text>
      ) : (
        lines.map((line, i) => (
          <text
            key={i}
            x={x + w * offset - measure(line) * lo * offset}
            y={y + (ascent + i * leading) * lo}
          >
            {line}
          </text>
        ))
      )}
    </g>
  );
}

export function Artboard({ scene }) {
  const uid = React.useId().replace(/[^a-zA-Z0-9]/g, "");
  const [, repaint] = React.useState(0);
  React.useEffect(() => {
    let alive = true;
    Promise.all(
      Object.keys(fonts).map((f) => document.fonts.load(font(f))),
    ).then(() => {
      if (alive) repaint(1);
    });
    return () => {
      alive = false;
    };
  }, []);
  const W = scene.cover ? 750 : 1500;
  return (
    <div
      className="spread artboard"
      style={{
        aspectRatio: W / 1000,
        isolation: "isolate",
        background: scene.paper,
        display: "block",
      }}
    >
      {scene.layers.map((l, i) => {
        const clip = l.kind === "foreground" && l.clip;
        if (l.kind === "foreground") {
          if (!clip) return null;
          l = scene.layers[l.imageLayer];
        }
        const pos = {
          position: "absolute",
          left: l.x + "%",
          top: l.y + "%",
          width: l.w + "%",
          height: l.h + "%",
          opacity: l.opacity,
        };
        if (l.kind === "image") {
          const windowId = uid + "-mask-" + i;
          const custom =
            /^\s*[Mm]/.test(l.window || "") && /[zZ]/.test(l.window);
          const fade =
            l.fade && l.fade !== "none" && l.feather
              ? (l.fade === "edges"
                  ? ["left", "right", "top", "bottom"]
                  : [l.fade]
                )
                  .map(
                    (edge) =>
                      `linear-gradient(to ${edge},black ${100 - l.feather}%,transparent)`,
                  )
                  .join(",")
              : undefined;
          const origin = l.focusX + "% " + l.focusY + "%";
          return (
            <div
              key={i}
              style={{
                ...pos,
                overflow: "hidden",
                clipPath: custom ? "url(#" + windowId + ")" : undefined,
                maskImage: fade,
                maskComposite: "intersect",
                mixBlendMode: l.blend,
                borderRadius:
                  l.shape === "oval"
                    ? "50%"
                    : l.shape === "arch"
                      ? "50% 50% 0 0 / 43% 43% 0 0"
                      : 0,
              }}
            >
              {custom && (
                <svg
                  width="0"
                  height="0"
                  style={{ position: "absolute" }}
                  aria-hidden="true"
                >
                  <defs>
                    <clipPath id={windowId} clipPathUnits="objectBoundingBox">
                      <path
                        transform="scale(.01)"
                        clipRule="evenodd"
                        d={l.window}
                      />
                    </clipPath>
                  </defs>
                </svg>
              )}
              <img
                alt=""
                src={l.url}
                style={{
                  display: "block",
                  width: "100%",
                  height: "100%",
                  clipPath: clip
                    ? `polygon(${clip.map(([x, y]) => x + "% " + y + "%").join(",")})`
                    : undefined,
                  objectFit: "cover",
                  objectPosition: origin,
                  transform: "scale(" + l.zoom + ")",
                  transformOrigin: origin,
                  filter: {
                    mono: "grayscale(1)",
                    warm: "sepia(.2)",
                    cool: "saturate(.78) hue-rotate(8deg)",
                  }[l.tone],
                }}
              />
            </div>
          );
        }
        if (l.kind === "shade") {
          const edge = ["top", "left", "right", "bottom"].includes(l.d)
            ? l.d
            : "bottom";
          return (
            <div
              key={i}
              style={{
                ...pos,
                background: `linear-gradient(to ${edge},transparent,${l.color})`,
              }}
            />
          );
        }
        if (l.kind === "type")
          return (
            <svg
              key={i}
              data-index={i}
              style={{
                position: "absolute",
                inset: 0,
                width: "100%",
                height: "100%",
              }}
              viewBox={`0 0 ${W} 1000`}
              preserveAspectRatio="none"
            >
              {lettering(l, W, i, uid + "-" + i)}
            </svg>
          );
        const props = {
          fill: l.stroke ? "none" : l.color,
          stroke: l.stroke ? l.color : "none",
          strokeWidth: l.stroke * 10,
          strokeLinejoin: "round",
          strokeLinecap: "round",
        };
        const w = (l.w * W) / 100,
          h = l.h * 10;
        return (
          <svg
            key={i}
            style={{ ...pos, overflow: "visible" }}
            viewBox={`0 0 ${w} ${h}`}
            preserveAspectRatio="none"
          >
            {l.kind === "ellipse" ? (
              <ellipse cx={w / 2} cy={h / 2} rx={w / 2} ry={h / 2} {...props} />
            ) : l.kind === "rect" ? (
              <rect width={w} height={h} {...props} />
            ) : (
              <path
                d={l.d}
                transform={`scale(${w / 100} ${h / 100})`}
                {...props}
                strokeWidth={(l.stroke * 1000) / Math.sqrt(w * h)}
              />
            )}
          </svg>
        );
      })}
    </div>
  );
}
