import React, { useId } from "react";

// Original single-line capitals. All paths share an 80 by 100 drawing grid.
// Stroke gauge and horizontal proportion are independent of the font files.
const alphabet = {
  A: "M0 100L40 0L80 100M18 60H62",
  B: "M0 0V100H48C93 100 89 48 49 48H0M0 0H45C87 0 84 48 45 48",
  C: "M77 21C60 -16 0 -6 0 50S60 116 77 79",
  D: "M0 0V100H30C96 100 96 0 30 0Z",
  E: "M78 0H0V100H78M0 48H61",
  F: "M78 0H0V100M0 48H61",
  G: "M78 22C55 -18 0 -2 0 50S80 125 80 54H45",
  H: "M0 0V100M80 0V100M0 50H80",
  I: "M40 0V100M10 0H70M10 100H70",
  J: "M10 0H75V65C75 113 2 112 2 65",
  K: "M0 0V100M78 0L0 65M34 38L80 100",
  L: "M0 0V100H80",
  M: "M0 100V0L40 61L80 0V100",
  N: "M0 100V0L80 100V0",
  O: "M40 0C94 0 94 100 40 100S-14 0 40 0Z",
  P: "M0 100V0H46C92 0 92 56 46 56H0",
  Q: "M40 0C94 0 94 100 40 100S-14 0 40 0ZM48 68L82 102",
  R: "M0 100V0H46C92 0 92 54 46 54H0M40 54L80 100",
  S: "M76 19C58 -14 2 -1 3 23C3 54 78 42 78 74C78 105 20 110 1 81",
  T: "M0 0H80M40 0V100",
  U: "M0 0V60C0 113 80 113 80 60V0",
  V: "M0 0L40 100L80 0",
  W: "M0 0L16 100L40 38L64 100L80 0",
  X: "M0 0L80 100M80 0L0 100",
  Y: "M0 0L40 52L80 0M40 52V100",
  Z: "M0 0H80L0 100H80",
  0: "M40 0C90 0 90 100 40 100S-10 0 40 0ZM13 83L67 17",
  1: "M12 25L44 0V100M12 100H76",
  2: "M3 26C8 -11 76 -11 76 24Q76 40 56 56L0 100H80",
  3: "M4 0H76L33 43C88 36 96 100 40 100Q8 100 0 80",
  4: "M64 100V0L0 70H80",
  5: "M77 0H8L3 47C49 17 99 57 66 89Q34 115 2 86",
  6: "M69 4C24 -14 0 29 0 66C0 111 78 111 78 66C78 23 0 23 0 66",
  7: "M0 0H80L22 100",
  8: "M40 47C-7 47 -7 0 40 0S87 47 40 47C-12 47 -12 100 40 100S92 47 40 47Z",
  9: "M11 96C56 114 80 71 80 34C80 -11 2 -11 2 34C2 77 80 77 80 34",
};
export const plainArt = {
  curve: 0,
  ink: "solid",
  drawn: false,
  width: 1,
  cutout: [],
};
export const canDraw = (text) => /^[a-zA-Z0-9 ]+$/.test(text);
const ctx = document.createElement("canvas").getContext("2d");
const align = { left: 0, center: 0.5, right: 1 };

export function Lettering({ run: r, text, layer, index, page, font }) {
  const uid = "type" + useId().replace(/[^a-zA-Z0-9]/g, "");
  const a = r.art,
    drawn = a.drawn && canDraw(text);
  const photo =
    a.ink === "photo" ? page.img : a.ink === "second" ? page.second : null;
  const turned = r.turn !== "flat";
  const x = r.x * 15,
    y = r.y * 10,
    w = r.w * 15,
    h = r.h * 10;
  const W = turned ? h : w,
    H = turned ? w : h;
  const weight = r.font === "sans" ? r.weight : 400;
  ctx.font = weight + " 100px " + font;
  const m = ctx.measureText(text);
  const chars = Array.from(text);
  const advance = (c) => (c === " " ? 52 : 105 + r.tracking * 100);
  const length = drawn
    ? chars.reduce((s, c) => s + advance(c), 0)
    : m.width + chars.length * r.tracking * 100;
  const ascent = drawn ? 114 : Math.max(74, m.actualBoundingBoxAscent + 4);
  const descent = drawn ? 14 : Math.max(8, m.actualBoundingBoxDescent + 4);
  const rise = (a.curve * H) / 100;
  // Inset both ends by the projected height of the outermost tilted glyph.
  const slope = (4 * Math.abs(rise)) / W;
  const margin =
    Math.min(
      0.26 * W,
      ((Math.min(H, r.size * 15) * slope) / Math.hypot(1, slope)) * 0.88,
    ) +
    0.01 * W;
  const size = Math.min(
    r.size * 15,
    ((H - Math.abs(rise)) * 100) / (ascent + descent),
    ((W - 2 * margin) * 100) / Math.max(1, length * a.width),
  );
  const scale = size / 100,
    span = W - 2 * margin;
  const start = (span - length * scale * a.width) * align[r.align];
  const base = (H + (ascent - descent) * scale + rise) / 2;
  const baseline =
    "M" +
    margin +
    " " +
    base +
    " q" +
    span / 2 +
    " " +
    -2 * rise +
    " " +
    span +
    " 0";
  const paint = photo ? "url(#" + uid + "photo)" : r.color;
  const cut = a.cutout.length >= 3;
  const hole = cut
    ? "M0 0H1500V1000H0Z M" +
      a.cutout.map((p) => p.x * 15 + " " + p.y * 10).join("L") +
      "Z"
    : "";
  const transform =
    "translate(" +
    (x + w / 2) +
    " " +
    (y + h / 2) +
    ") rotate(" +
    (turned ? (r.turn === "up" ? -90 : 90) : 0) +
    ") translate(" +
    -W / 2 +
    " " +
    -H / 2 +
    ")";
  let cursor = start;
  const letters = drawn ? (
    <g
      stroke={photo ? "white" : paint}
      fill="none"
      strokeWidth={3 + (r.weight - 200) * 0.023}
      strokeLinejoin="round"
      strokeLinecap="round"
    >
      {chars.map((c, k) => {
        const step = advance(c) * scale * a.width;
        const t = (cursor + step / 2) / span;
        const px = margin + cursor + step / 2,
          py = base - 4 * rise * t * (1 - t);
        const angle = (Math.atan(((8 * t - 4) * rise) / span) * 180) / Math.PI;
        cursor += step;
        return c === " " ? null : (
          <path
            key={k}
            d={alphabet[c.toUpperCase()]}
            transform={
              "translate(" +
              px +
              " " +
              py +
              ") rotate(" +
              angle +
              ") scale(" +
              scale * a.width +
              " " +
              scale +
              ") translate(-40 -100)"
            }
          />
        );
      })}
    </g>
  ) : null;
  return (
    <svg
      data-kind="title"
      data-display="true"
      data-layer={layer}
      data-run={index}
      aria-label={text}
      role="img"
      viewBox="0 0 1500 1000"
      style={{ inset: 0, width: "100%", height: "100%" }}
    >
      <defs>
        {cut && (
          <clipPath id={uid + "cut"}>
            <path d={hole} clipRule="evenodd" />
          </clipPath>
        )}
        <path id={uid + "curve"} d={baseline} />
        {photo && (
          <pattern
            id={uid + "photo"}
            patternUnits="userSpaceOnUse"
            width={W}
            height={H}
          >
            <image
              href={photo.url}
              width={W}
              height={H}
              preserveAspectRatio="xMidYMid slice"
            />
          </pattern>
        )}
      </defs>
      <g clipPath={cut ? "url(#" + uid + "cut)" : undefined}>
        <g transform={transform}>
          {drawn ? (
            photo ? (
              <>
                <defs>
                  <mask
                    id={uid + "ink"}
                    maskUnits="userSpaceOnUse"
                    x={0}
                    y={0}
                    width={W}
                    height={H}
                  >
                    {letters}
                  </mask>
                </defs>
                <rect
                  width={W}
                  height={H}
                  fill={paint}
                  mask={"url(#" + uid + "ink)"}
                />
              </>
            ) : (
              letters
            )
          ) : (
            <text
              fill={paint}
              fontFamily={font}
              fontSize={size}
              fontWeight={weight}
              letterSpacing={r.tracking * size}
              textAnchor={["start", "middle", "end"][align[r.align] * 2]}
              textLength={length * scale * a.width}
              lengthAdjust="spacingAndGlyphs"
            >
              <textPath
                href={"#" + uid + "curve"}
                startOffset={align[r.align] * 100 + "%"}
              >
                {text}
              </textPath>
            </text>
          )}
        </g>
      </g>
    </svg>
  );
}
