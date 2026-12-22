import { Artboard } from "./Artboard.jsx";
import React from "react";

// A continuous, variable-radius slide winding behind the cover type.
function Cover({ feature: f, title, back = false }) {
  if (f.directed)
    return (
      <div className="leaf">
        <Artboard scene={back ? f.back : f.front} />
      </div>
    );
  const [lead, ...rest] = title.toUpperCase().split(/\s+/);
  const font = {
    poster: "Anton",
    sans: "DM Sans Variable",
    serif: "DM Serif Display",
  }[f.display];
  const thread = back
    ? "M -200 1100 C 250 1000 330 1200 680 960 S 1200 600 1320 850"
    : "M -160 860 C 110 760 210 1110 430 1000 C 620 905 530 630 775 650 C 1010 670 1040 1060 750 1140 C 400 1240 310 1030 65 1420";
  const colors = [
    f.secondary,
    f.ivory,
    f.ink,
    f.accent,
    f.ink,
    f.ivory,
    f.secondary,
  ];
  const line = (text, y, height, color) => (
    <text
      x="66"
      y={y}
      fontSize={height}
      fontWeight={f.display === "sans" ? 850 : 400}
      fontFamily={font}
      letterSpacing="-4"
      textLength="868"
      lengthAdjust="spacingAndGlyphs"
      fill={color}
    >
      {text}
    </text>
  );
  const initials = title
    .split(/\s+/)
    .map((t) => t[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
  return (
    <div className="leaf">
      <svg
        width="100%"
        height="100%"
        viewBox="0 0 1000 1320"
        preserveAspectRatio="xMidYMid slice"
        style={{ display: "block", background: f.ink }}
      >
        <rect width="1000" height="1320" fill={f.ink} />
        <g fill="none">
          {[204, 177, 145, 131, 66, 54, 24].map((sw, i) => (
            <path key={sw} d={thread} strokeWidth={sw} stroke={colors[i]} />
          ))}
        </g>
        {back ? (
          <g>
            {Array.from({ length: 9 }, (_, i) => (
              <circle
                key={i}
                cx="500"
                cy="445"
                r={120 + i * 12}
                stroke={i === 4 ? f.accent : f.secondary}
                strokeWidth={i === 4 ? 8 : 2}
                fill="none"
              />
            ))}
            <text
              x="500"
              y="496"
              fontFamily={font}
              fontSize="119"
              textAnchor="middle"
              fill={f.ivory}
            >
              {initials}
            </text>
          </g>
        ) : (
          <>
            <g
              fill={f.ivory}
              fontFamily="DM Sans Variable"
              fontSize="23"
              letterSpacing="4"
              fontWeight="650"
            >
              <text x="70" y="102">
                01
              </text>
              <path d="M 136 93 H 858" stroke={f.ivory} strokeWidth="2" />
              <text x="937" textAnchor="end" y="102">
                {String(f.beats.length).padStart(2, "0")}
              </text>
            </g>
            {line(
              lead,
              rest.length ? 345 : 465,
              rest.length ? 211 : 280,
              f.ivory,
            )}
            {rest.length > 0 && line(rest.join(" "), 535, 183, f.accent)}
          </>
        )}
      </svg>
    </div>
  );
}

// At trim the two leaves meet at x=154.5 mm in one 309 mm-wide drawing.
// Continue the drawing into the 3 mm inner bleed on both sides.
export function FeaturePrint({ plan, spread, reading }) {
  const title = plan.spreads[0].heading;
  if (reading)
    return (
      <section className="print reading">
        <style>
          {
            "@page cover {size:150mm 200mm;margin:0} @media print {.reading .leaf {page:cover;width:150mm;height:200mm;overflow:hidden;contain:strict} .reading .leaf>svg{width:100%;height:100%} .reading .interior {width:300mm; height:200mm; overflow:hidden; contain:strict}}"
          }
        </style>
        <Cover feature={plan.feature} title={title} />
        {plan.spreads.map((_, i) => (
          <div key={i} className="interior">
            {spread(i)}
          </div>
        ))}
        <Cover feature={plan.feature} title={title} back />
      </section>
    );
  return (
    <section className="print featurePrint">
      <style>{"@page {size:156mm 206mm; margin:0}"}</style>
      <Cover feature={plan.feature} title={title} />
      {plan.spreads.map((_, i) => (
        <React.Fragment key={i}>
          <div className="leaf">
            <div className="halfSpread">{spread(i)}</div>
          </div>
          <div className="leaf">
            <div className="halfSpread verso">{spread(i)}</div>
          </div>
        </React.Fragment>
      ))}
      <Cover feature={plan.feature} title={title} back />
    </section>
  );
}
