import React from "react";
export const modes = {
  original: "Keep my words",
  polish: "Polish my writing",
  create: "Write from notes & photos",
};
export function initialMode(book) {
  return book.story.trim().length < 160 ? "create" : "original";
}
export function Writing({ mode, change }) {
  return (
    <label className="writing">
      Writing
      <select value={mode} onChange={(e) => change(e.target.value)}>
        {Object.entries(modes).map(([k, v]) => (
          <option key={k} value={k}>
            {v}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Draft({ book, trial }) {
  if (!trial.writing || trial.writing === "original") return null;
  return (
    <details className="draft">
      <summary>Read the draft · {modes[trial.writing]}</summary>
      <small>YOUR NOTES</small>
      <p>{book.story || "Photos only"}</p>
      {trial.beats.map((b, i) => (
        <div key={i}>
          <strong>{b.heading}</strong>
          <p>{b.text || "Photo only"}</p>
        </div>
      ))}
      <small>Edit the draft in Storyboard before saving your edition.</small>
    </details>
  );
}
