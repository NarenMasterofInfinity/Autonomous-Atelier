// Local, editable starting points. The silhouette is specific to the Orbit fixture.
import { plainArt } from "./Lettering.jsx";
const cream = "#fff5df",
  midnight = "#071427",
  amber = "#ffb953";
const photo = (x, y, w, h) => ({ kind: "photo", x, y, w, h });
const body = (x, y, color) => ({
  kind: "body",
  x,
  y,
  w: 39,
  h: 21,
  font: "sans",
  size: 1.88,
  color,
});
const block = (x, y, w, h, color, opacity = 1) => ({
  kind: "block",
  x,
  y,
  w,
  h,
  color,
  opacity,
});
const title = (x, y, w, h, font, color, art, props = {}) => ({
  kind: "title",
  runs: [
    {
      take: 1,
      x,
      y,
      w,
      h,
      font,
      color,
      size: 32,
      weight: 500,
      turn: "flat",
      align: "center",
      tracking: 0,
      leading: 1,
      art: { ...plainArt, ...art },
      ...props,
    },
  ],
});
const rocket = [
  [48.2, 82],
  [48.2, 45],
  [48.6, 42],
  [48.6, 34],
  [49, 31.7],
  [49.9, 29.8],
  [50.8, 29.8],
  [51.8, 32],
  [52.2, 34],
  [52.2, 42],
  [52.6, 45],
  [52.6, 82],
].map(([x, y]) => ({ x: x * 1.16, y: 100 + (y - 100) * 1.16 }));
const blend = (x, w, fade, feather) => ({
  ...photo(x, 0, w, 100),
  zoom: 1,
  anchorX: 50,
  anchorY: 50,
  fade,
  feather,
});
export function studies(page, isRocket) {
  const image = !!page.img;
  const parts = Math.min(3, (page.heading || "").trim().split(/\s+/).length);
  const signal = Array.from(
    { length: parts },
    (_, i) =>
      title(
        4,
        8 + (i * 45) / parts,
        41,
        45 / parts,
        "sans",
        i === 0 && parts > 1 ? amber : cream,
        { drawn: true, width: 0.76 },
        {
          weight: 460,
          tracking: 0.11,
          align: "left",
          size: parts > 1 ? 8 : 20,
        },
      ).runs[0],
  );
  return [
    ...(isRocket
      ? [
          {
            name: "Behind the launch",
            reason:
              "The rocket interrupts the lettering, bringing the launchpad forward.",
            paper: midnight,
            layers: [
              {
                ...blend(0, 100, "left", 57),
                zoom: 1.16,
                anchorX: 0,
                anchorY: 100,
              },
              block(0, 0, 100, 100, midnight, 0.15),
              title(
                3,
                6,
                94,
                51,
                "serif",
                cream,
                { cutout: rocket },
                { tracking: -0.045 },
              ),
              body(7, 65, cream),
            ],
          },
        ]
      : []),
    ...(image
      ? [
          {
            name: "Close portrait",
            reason:
              "The portrait crosses the fold and dissolves into the space between two lines of type.",
            paper: "#100f15",
            layers: [
              blend(0, 62, "right", 38),
              parts > 1
                ? {
                    kind: "title",
                    runs: [
                      title(
                        54,
                        16,
                        42,
                        21,
                        "serif",
                        cream,
                        {},
                        {
                          take: Math.ceil(
                            page.heading.trim().split(/\s+/).length / 2,
                          ),
                          tracking: -0.045,
                          align: "left",
                        },
                      ).runs[0],
                      title(
                        54,
                        37,
                        42,
                        17,
                        "serif",
                        "#ff9862",
                        {},
                        { tracking: -0.025, align: "right" },
                      ).runs[0],
                    ],
                  }
                : title(
                    53,
                    18,
                    43,
                    34,
                    "serif",
                    cream,
                    {},
                    { tracking: -0.04 },
                  ),
              { ...body(60, 65, cream), w: 35 },
            ],
          },
          {
            name: "Afterglow",
            reason:
              "A wide field of light gives way to a quiet lower margin for the final lines.",
            paper: "#060c18",
            layers: [
              blend(0, 100, "bottom", 65),
              title(
                2,
                21,
                96,
                44,
                "serif",
                cream,
                { curve: 22 },
                { tracking: 0.025 },
              ),
              body(55, 76, cream),
            ],
          },
          {
            name: "Daylight",
            reason:
              "The photograph becomes the ink, with a second crop across the foot of the spread.",
            paper: "#f3efe4",
            layers: [
              title(
                2,
                1,
                96,
                58,
                "poster",
                midnight,
                { ink: "photo", width: 1.18 },
                { size: 46, tracking: -0.025 },
              ),
              body(55, 60, midnight),
              block(5, 61, 39, 0.28, midnight),
              photo(0, 84, 100, 16),
            ],
          },
        ]
      : []),
    {
      name: "High arc",
      reason: "A rising baseline follows the contour of the horizon.",
      paper: midnight,
      layers: [
        ...(image
          ? [photo(0, 0, 100, 100), block(0, 0, 100, 100, midnight, 0.54)]
          : []),
        title(
          1,
          4,
          98,
          58,
          "serif",
          cream,
          { curve: 32 },
          { size: 22, tracking: 0.065 },
        ),
        {
          kind: "path",
          x: 0,
          y: 42,
          w: 100,
          h: 34,
          d: "M 0 92 Q 50 -45 100 92",
          color: amber,
          stroke: 0.4,
          filled: false,
          opacity: 0.9,
        },
        body(55, 76, cream),
      ],
    },
    {
      name: "Signal",
      reason:
        "Geometric capitals drawn from open strokes set a precise rhythm across the spread.",
      paper: midnight,
      layers: [
        ...(image ? [photo(50, 0, 50, 100)] : [block(50, 0, 50, 100, amber)]),
        { kind: "title", runs: signal },
        block(5, 58, 39, 0.18, amber),
        body(5, 65, cream),
      ],
    },
  ];
}
