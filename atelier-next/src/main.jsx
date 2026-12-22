import { Artboard } from "./Artboard.jsx";
import { FeaturePrint } from "./FeaturePrint.jsx";
import autoPlan from "./orbit-auto.json";
import shortSample from "./orbit-short.json";
import { studies } from "./Studies.js";
import { TypeEditor } from "./TypeEditor.jsx";
import orbitTypography from "./orbit-typography.json";
import orbitRedesign from "./orbit-redesign.json";
import { Refine } from "./Refine.jsx";
import orbitReview from "./orbit-review.json";
import { Explore } from "./Explore.jsx";
import orbitTrial from "./orbit-explore.json";
import winner from "./orbit-winner.json";
import orbit from "./orbit.json";
import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Asterisk,
  Images,
  Activity,
  Printer,
  ArrowDownToLine,
  Plus,
  X,
  ChevronRight,
  ChevronLeft,
  Maximize2,
  Minimize2,
  Check,
  BookOpen,
  ArrowUpRight,
} from "lucide-react";
import "@fontsource-variable/dm-sans";
import "@fontsource/anton/latin-400.css";
import "@fontsource/dm-serif-display/latin-400.css";
import "@fontsource/dm-serif-display/latin-400-italic.css";
import "./style.css";
import { Storyboard, plannedPages } from "./Storyboard.jsx";
import {
  Scene,
  directions,
  shortlist,
  essay,
  pairDirections,
  trajectory,
} from "./design.jsx";
import {
  request,
  uploadLocal,
  saveBook,
  loadBook,
  versions,
} from "./storage.js";
import { Columns2, FolderOpen, Save, Sparkles } from "lucide-react";

const demo = {
  title: "Orbit",
  photos: ["rocket.jpg", "astronaut.png", "hubble_deep_field.jpg"].map(
    (name) => ({
      name,
      url: window.sampleAssets?.["/sample/" + name] ?? "/sample/" + name,
    }),
  ),
  story: `Before the roar, there is a peculiar stillness. The tower lights come on one by one. A machine built for the sky waits patiently on the ground.

From up here, the horizon bends. Home becomes a wash of blue and white, close enough to touch and impossibly far away.

Beyond the glass, each point of light holds a different history. To look out into the night is to look back in time.`,
};
const styles = ["Editorial", "Cinema", "Modern", "Photo essay"];
function paginate({ story, photos }, style) {
  const blocks = story.split(/\n\s*\n/).flatMap((p) => {
    const chunks = [];
    let rest = p.trim();
    while (rest.length > 230) {
      const i = rest.lastIndexOf(" ", 230);
      const end = i > 110 ? i : 230;
      chunks.push(rest.slice(0, end));
      rest = rest.slice(end).trimStart();
    }
    return rest ? [...chunks, rest] : chunks;
  });
  const groups = [];
  for (let n = 0; n < photos.length;) {
    const remaining = photos.length - n,
      needed = blocks.length - groups.length;
    const pair =
      style === "Photo essay" && n > 0 && remaining >= 2 && remaining > needed;
    groups.push({ img: photos[n], second: pair ? photos[n + 1] : undefined });
    n += pair ? 2 : 1;
  }
  return Array.from(
    { length: Math.max(1, blocks.length, groups.length) },
    (_, i) => ({ text: blocks[i], ...groups[i] }),
  );
}
const num = (i) => String(i).padStart(2, "0");
function Spread({ page, i, title, style }) {
  const heading = i === 0 ? title : num(i + 1);
  return (
    <div className={"spread " + style + " " + (i % 2 ? "reverse" : "")}>
      <div className="photo">
        {page.img ? (
          <img src={page.img.url} alt={page.img.name} />
        ) : (
          <Asterisk strokeWidth={1} size="100%" />
        )}
        <span>{num(2 * i + 1)}</span>
      </div>
      <div className="paper">
        <div className="running">
          <span>{i ? title : "Volume 01"}</span>
          <span>№ {num(i + 1)}</span>
        </div>
        <div
          className="headline"
          style={{
            fontSize:
              Math.min(
                19,
                79 / Math.max(1, heading.length),
                ...heading.split(/\s/).map((s) => 66 / Math.max(1, s.length)),
              ) + "cqw",
          }}
        >
          {heading}
        </div>
        <div className="ornament">
          <Asterisk strokeWidth={2.4} />
          <i />
        </div>
        <div className="copy">{page.text}</div>
        <div className="folio">
          <b />
          {num(2 * i + 2)}
        </div>
      </div>
    </div>
  );
}
function App() {
  const [book, setBook] = useState(demo),
    [style, setStyle] = useState(styles[0]),
    [current, go] = useState(0),
    [panel, open] = useState(""),
    [refs, setRefs] = useState([]),
    [focus, expand] = useState(false),
    [pins, pin] = useState([]),
    [error, warn] = useState("");
  const [service, status] = useState(window.sampleAssets ? null : undefined),
    [shelf, list] = useState([]),
    [choices, choose] = useState({}),
    [runs, record] = useState({}),
    [busy, work] = useState(""),
    [progress, setProgress] = useState(""),
    [notice, message] = useState(""),
    [saved, mark] = useState(""),
    [large, zoom] = useState(null);
  const [allowSol, setSol] = useState(false);
  const dialog = useRef(),
    input = useRef();
  const sample =
    book.photos === demo.photos &&
    book.story === demo.story &&
    book.title === demo.title;
  const [plan, setPlan] = useState(window.sampleAssets ? orbit : null);
  const [trial, setTrial] = useState(null);
  const gallery = trial || (sample ? orbitTrial : null);
  const example = gallery === orbitTrial || !!gallery?.sampleEdition;
  function existingEdition(i) {
    if (example && i === winner.selected) return winner;
    const d = gallery.directions[i];
    if (
      gallery.source === shortSample.trial.source &&
      i === shortSample.plan.selected &&
      JSON.stringify(gallery.directions) ===
        JSON.stringify(shortSample.trial.directions)
    )
      return shortSample.plan;
    if (gallery.beats.length <= 2) {
      const { directions, beats, exploration, ...metadata } = gallery;
      return {
        ...metadata,
        publication: true,
        selected: i,
        locked: beats.length,
        concept: d.name,
        direction: d.language,
        spreads: beats.map((b, j) => ({ ...b, scene: d.scenes[j] })),
      };
    }
    return [pending, plan].find(
      (p) =>
        p?.source === gallery.source &&
        p?.selected === i &&
        JSON.stringify(p.spreads.slice(0, p.locked).map((b) => b.scene)) ===
          JSON.stringify(d.scenes),
    );
  }
  const [art, setArt] = useState(null);
  const refined = winner.spreads.map((b, i) =>
    i === 0 ? { ...b, scene: orbitReview.changes[0].scene } : b,
  );
  const recomposed = refined.map((b, i) =>
    i === 2 ? { ...b, scene: orbitRedesign.options[1].scene } : b,
  );
  const demoReview =
    plan?.source === winner.source && !Object.keys(choices).length
      ? JSON.stringify(plan.spreads) === JSON.stringify(winner.spreads)
        ? orbitReview
        : JSON.stringify(plan.spreads) === JSON.stringify(refined)
          ? orbitRedesign
          : JSON.stringify(plan.spreads) === JSON.stringify(recomposed)
            ? orbitTypography
            : null
      : null;
  const [pending, previewPlan] = useState(null);
  const pages = plan ? plannedPages(book, plan) : paginate(book, style),
    index = Math.min(current, pages.length - 1);
  const title = book.title.trim() || "Untitled";
  const designing = !!service?.model && !sample && book.photos.length > 0;
  const page = pages[index],
    heading = page.heading || (index === 0 ? title : num(index + 1));
  const bookRefs = shortlist(refs, pins, {
    text: book.story,
    img: book.photos[0],
  });
  const inspiration = shortlist(refs, pins, page);
  const [allDirections, showAll] = useState(false);
  const review = runs[index]?.critique;
  const concepts = [
    ...(runs[index]?.designs || []),
    ...(choices[index]?.name === "Custom typography" && !review
      ? [choices[index]]
      : []),
    ...(page.scene && !review ? [page.scene] : []),
    ...(review && !allDirections
      ? []
      : page.second
        ? pairDirections(page, index)
        : [
            ...directions(page, index),
            trajectory(page, index),
            ...studies(page, page.img?.url === demo.photos[0].url),
          ]),
  ];
  function dirty() {
    mark("");
    warn("");
  }
  function resetDesigns() {
    setArt(null);
    setPlan(null);
    previewPlan(null);
    choose({});
    record({});
    dirty();
  }
  function compare() {
    showAll(false);
    setSol(false);
    zoom(null);
    message("");
    open("Compare designs");
  }
  async function run(label, task) {
    if (busy) return;
    work(label);
    message("");
    warn("");
    try {
      await task();
    } catch (e) {
      message(e.message);
      warn(e.message);
    } finally {
      setProgress("");
      work("");
    }
  }
  async function save() {
    const { id } = await saveBook(
      { book, trial, plan, style, choices, runs, pins, current: index },
      service,
    );
    mark("Saved · v" + id);
  }
  function showBooks() {
    open("Saved books");
    run("Loading", async () => list(await versions(service)));
  }
  async function restore(id) {
    if (!saved && !sample && !confirm("Replace your unsaved edits?")) return;
    const short = id === "short-example";
    const automatic = id === "auto-example";
    const data = automatic
      ? {
          book: { ...demo, story: shortSample.book.story },
          plan: autoPlan,
          pins: autoPlan.references,
        }
      : short
        ? {
            book: { ...demo, story: shortSample.book.story },
            trial: shortSample.trial,
            pins: shortSample.trial.references,
          }
        : id
          ? await loadBook(id, service)
          : { book: await request("wonderla", {}), style: "Photo essay" };
    book.photos.forEach(discard);
    setBook(data.book);
    setTrial(data.trial || null);
    setArt(null);
    setPlan(data.plan || null);
    previewPlan(null);
    choose(data.choices || {});
    record(data.runs || {});
    pin(data.pins || []);
    setStyle(data.style || styles[0]);
    go(data.current || 0);
    mark(id && !short && !automatic ? "Saved · v" + id : "");
    if (short) {
      open("Explore directions");
      return;
    }
    if (data.job) {
      if (["refine", "redesign"].includes(data.job.mode)) open("Visual review");
      else if (["explore", "judge"].includes(data.job.mode))
        open("Explore directions");
      else if (
        data.job.mode === "complete" ||
        data.job.mode === "book" ||
        data.job.result?.publication
      )
        open("Storyboard");
      else compare();
      await follow(id, data.current, data.job);
    } else open("");
  }
  async function follow(id, spread, job) {
    while (job.state === "running") {
      work("Processing");
      setProgress(job.progress || "");
      await new Promise((resolve) => setTimeout(resolve, 1100));
      job = await request("runs/" + id);
    }
    if (job.state !== "ready") {
      const estimate = (job.attempts || []).reduce(
        (sum, a) => sum + (a.estimate || 0),
        0,
      );
      message(
        (job.message || "Generation interrupted. No automatic resubmission.") +
          (estimate ? " Reported usage ≈ $" + estimate.toFixed(4) : ""),
      );
      return;
    }
    if (job.result.refinement) {
      setArt(job.result);
      open("Visual review");
      dialog.current.scrollTop = 0;
      return;
    }
    if (job.result.exploration) {
      setTrial(job.result);
      if (job.mode !== "judge") previewPlan(null);
      open("Explore directions");
      dialog.current.scrollTop = 0;
      return;
    }
    if (job.result.publication) {
      previewPlan(job.result);
      open("Storyboard");
      dialog.current.scrollTop = 0;
      return;
    }
    showAll(false);
    record((old) => ({ ...old, [spread]: job.result }));
    zoom(null);
    setSol(false);
    dialog.current.scrollTop = 0;
  }
  async function generate(mode = "generate", source = null) {
    const photos = await Promise.all(book.photos.map(uploadLocal));
    const local = { ...book, photos };
    const { id } = await saveBook(
      {
        book: local,
        trial: ["complete", "judge"].includes(mode) ? gallery : trial,
        plan,
        style,
        choices,
        runs,
        pins,
        current: index,
      },
      true,
    );
    mark("Saved · v" + id);
    if (
      ["explore", "judge", "complete", "book", "refine", "redesign"].includes(
        mode,
      )
    ) {
      const job = await request("runs/" + id, {
        title,
        text: "",
        mode,
        selection: mode === "complete" ? source : null,
        note: ["explore", "redesign"].includes(mode) ? source.note : "",
        writing:
          mode === "explore" || mode === "book" ? source.writing : "original",
        print_review: mode === "book" && source.review,
        typography: mode === "redesign" && !!source.typography,
        target: mode === "redesign" ? source.target : null,
        references: ["refine", "redesign"].includes(mode)
          ? []
          : ["complete", "judge"].includes(mode)
            ? gallery.references
            : bookRefs.map((r) => r.id),
      });
      await follow(id, index, job);
      return;
    }
    const { img, second } = (
      plan ? plannedPages(local, plan) : paginate(local, style)
    )[index];
    const job = await request("runs/" + id, {
      title: heading,
      text: page.text || "",
      photo: img?.url || null,
      second: second?.url || null,
      mode,
      source,
      references: mode === "local" ? [] : inspiration.map((r) => r.id),
      allow_sol: allowSol,
    });
    await follow(id, index, job);
  }
  async function applyEdits(included, option) {
    const report = art || demoReview;
    const changes = report.redesign
      ? [{ spread: report.spread, scene: report.options[option].scene }]
      : report.changes.filter((c) => included.includes(c.spread));
    const edition = {
      ...plan,
      locked: 0,
      spreads: plan.spreads.map((b, i) => ({
        ...b,
        scene:
          changes.find((c) => c.spread === i)?.scene || choices[i] || b.scene,
      })),
      input: plan.input + report.input,
      output: plan.output + report.output,
      estimate: plan.estimate + report.estimate,
      attempts: [...plan.attempts, ...report.attempts],
      revision: {
        assessment: report.assessment,
        edited: included,
        estimate: report.estimate,
      },
    };
    await applyPlan(edition, included[0]);
  }
  async function applyPlan(edition = pending, first = 0) {
    const { id } = await saveBook(
      {
        book,
        trial,
        style,
        plan: edition,
        choices: {},
        runs: {},
        pins,
        current: first,
      },
      service,
    );
    setArt(null);
    setPlan(edition);
    previewPlan(null);
    choose({});
    record({});
    go(first);
    mark("Saved · v" + id);
    open("");
  }
  async function selectDesign(c) {
    const selected = { ...choices, [index]: c };
    setArt(null);
    choose(selected);
    dirty();
    if (service && runs[index]) {
      const { id } = await saveBook(
        {
          book,
          trial,
          plan,
          style,
          choices: selected,
          runs,
          pins,
          current: index,
        },
        true,
      );
      mark("Saved · v" + id);
    }
    open("");
  }
  const update = (diff) => {
    setTrial(null);
    setBook((old) => ({ ...old, ...diff }));
    previewPlan(null);
    if (plan || diff.photos) resetDesigns();
    else {
      dirty();
      const next = paginate({ ...book, ...diff }, style);
      // Keep custom geometry through text edits. Drop stale AI suggestions.
      choose((old) =>
        Object.fromEntries(
          Object.entries(old).filter(
            ([k]) =>
              next[k] &&
              pages[k]?.img === next[k].img &&
              pages[k]?.second === next[k].second,
          ),
        ),
      );
      record((old) =>
        Object.fromEntries(
          Object.entries(old).filter(
            ([k]) =>
              next[k] &&
              pages[k]?.text === next[k].text &&
              pages[k].img === next[k].img &&
              pages[k].second === next[k].second &&
              !(k === "0" && diff.title !== undefined),
          ),
        ),
      );
    }
    go(0);
  };
  useEffect(() => {
    if (window.sampleAssets) return;
    request("status")
      .then(status)
      .catch(() => status(null));
    fetch("/api/references")
      .then((r) => r.json())
      .then(setRefs)
      .catch(() => setRefs([]));
  }, []);
  useEffect(() => {
    if (panel) {
      dialog.current.showModal();
      dialog.current.scrollTop = 0;
    } else {
      message("");
      dialog.current.close();
    }
  }, [panel]);
  useEffect(() => {
    const key = (e) => {
      if (panel || ["INPUT", "TEXTAREA"].includes(e.target.tagName)) return;
      if (e.key === "ArrowRight") go(Math.min(index + 1, pages.length - 1));
      if (e.key === "ArrowLeft") go(Math.max(0, index - 1));
      if (e.key === "Escape") expand(false);
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [panel, index, pages.length]);
  function discard(photo) {
    if (photo.url.startsWith("blob:")) URL.revokeObjectURL(photo.url);
  }
  async function upload(e) {
    const files = Array.from(e.target.files);
    e.target.value = "";
    const loaded = await Promise.all(
      files.map(async (f) => {
        if (!["image/jpeg", "image/png", "image/webp"].includes(f.type))
          return null;
        const img = new Image();
        img.src = URL.createObjectURL(f);
        try {
          await img.decode();
          return { name: f.name, url: img.src };
        } catch {
          URL.revokeObjectURL(img.src);
          return null;
        }
      }),
    );
    if (loaded.some(Boolean)) resetDesigns();
    warn(
      loaded.includes(null)
        ? "Some images could not be read. Try JPG, PNG or WebP."
        : "",
    );
    setBook((old) => ({
      ...old,
      photos: [...old.photos, ...loaded.filter(Boolean)],
    }));
  }
  const spread = spreadRenderer(pages, title, style, choices);
  async function download(draft = null) {
    const sourcePages = draft ? plannedPages(book, draft) : pages;
    await run("Preparing PDF", async () => {
      const output = await Promise.all(
        sourcePages.map(async (page, i) => ({
          ...page,
          img: await uploadLocal(page.img),
          second: await uploadLocal(page.second),
          scene: draft ? page.scene : choices[i] || page.scene,
        })),
      );
      const res = await fetch("/api/pdf", {
        method: "POST",
        headers: { "X-Atelier": "studio", "Content-Type": "application/json" },
        body: JSON.stringify({
          title,
          style,
          pages: output,
          feature: (draft || plan)?.feature,
        }),
      });
      if (
        !res.ok ||
        !res.headers.get("content-type")?.includes("application/pdf")
      )
        throw Error(
          "Couldn’t create the PDF. Try Print or check the local studio.",
        );
      const a = document.createElement("a");
      a.href = URL.createObjectURL(await res.blob());
      a.download =
        (title.replace(/[\\/:*?"<>|]/g, "-").trim() || "Book") + ".pdf";
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 60000);
    });
  }
  return (
    <>
      <div
        inert={busy === "Saving" || undefined}
        className={"app " + (focus ? "focus" : "")}
      >
        <header>
          <div className="logo">
            <Asterisk size={34} strokeWidth={3.5} /> Atelier
          </div>
          <nav>
            <button
              onClick={showBooks}
              disabled={!!busy || service === undefined}
            >
              <FolderOpen />
              Books
            </button>
            <button onClick={() => open("Inspiration")}>
              <Images />
              Inspiration{pins.length ? " · " + pins.length : ""}
            </button>
            <button onClick={() => open("Insights")}>
              <Activity />
              Insights
            </button>
            <button
              title="Print"
              aria-label="Print"
              className={service ? "" : "solid"}
              onClick={() => window.print()}
            >
              <Printer />
              {!service && "Print / PDF"}
            </button>
            {service && (
              <button
                className="solid"
                onClick={() => download()}
                disabled={!!busy}
                aria-label="Download PDF"
              >
                <ArrowDownToLine />
                {busy === "Preparing PDF" ? "Preparing…" : "Download PDF"}
              </button>
            )}
          </nav>
        </header>
        <aside>
          <div className="row">
            <h2>Your book</h2>
            <button
              className="link"
              onClick={() => {
                if (
                  !sample &&
                  (book.story || book.title || book.photos.length) &&
                  !window.confirm("Replace this draft with the sample book?")
                )
                  return;
                book.photos.forEach(discard);
                update(sample ? { title: "", story: "", photos: [] } : demo);
                warn("");
              }}
            >
              {sample ? "Start blank" : "Load sample"}
            </button>
          </div>
          <label>
            Title
            <input
              maxLength={48}
              value={book.title}
              placeholder="Untitled"
              onChange={(e) => update({ title: e.target.value })}
            />
          </label>
          <label>
            Story
            <textarea
              placeholder="Add a memory or let the photos speak."
              value={book.story}
              onChange={(e) => update({ story: e.target.value })}
            />
          </label>
          <div className="row">
            <strong>Photos · {book.photos.length}</strong>
            <button className="link" onClick={() => input.current.click()}>
              <Plus />
              Add photos
            </button>
          </div>
          <input
            hidden
            ref={input}
            type="file"
            multiple
            accept="image/jpeg,image/png,image/webp"
            onChange={upload}
          />
          <div className="photos">
            {book.photos.map((p, i) => (
              <div key={p.url}>
                <img src={p.url} alt={p.name} />
                <button
                  aria-label={"Remove " + p.name}
                  onClick={() => {
                    discard(p);
                    update({ photos: book.photos.filter((_, j) => i !== j) });
                  }}
                >
                  <X />
                </button>
              </div>
            ))}
          </div>
          {error && <p>{error}</p>}

          {plan && (
            <small className="activePlan">
              {plan.concept} · Editing source material returns to manual layout.
              Your saved edition stays in Books.
            </small>
          )}
          {designing && (
            <button
              className="solid designBook"
              disabled={!!busy}
              onClick={() => {
                message("");
                open("Storyboard");
              }}
            >
              <Sparkles />
              {plan ? "View book" : "Design book"}
            </button>
          )}
          <details className="manualLayouts" open={!designing}>
            <summary>Manual layouts</summary>
            <div className="choices">
              {styles.map((s) => (
                <button
                  key={s}
                  aria-pressed={!plan && !choices[index] && style === s}
                  onClick={() => {
                    if (plan) {
                      setArt(null);
                      setPlan(null);
                      previewPlan(null);
                    }
                    if (
                      plan ||
                      style === "Photo essay" ||
                      s === "Photo essay"
                    ) {
                      go(0);
                      record({});
                    }
                    setStyle(s);
                    choose({});
                    dirty();
                  }}
                >
                  <span aria-hidden="true" className={s.replace(" ", "")}>
                    Aa
                  </span>
                  {s}
                  {!plan && !choices[index] && style === s && <Check />}
                </button>
              ))}
            </div>
            {designing && (
              <div className="row">
                <button
                  onClick={() => {
                    message("");
                    open("Explore directions");
                  }}
                >
                  Explore
                </button>
                <button onClick={compare}>Compare designs</button>
              </div>
            )}
          </details>
          {choices[index] && (
            <div className="row">
              <strong>{choices[index].name}</strong>
              <button
                className="link"
                onClick={() => {
                  const next = { ...choices };
                  delete next[index];
                  choose(next);
                  dirty();
                }}
              >
                Reset spread
              </button>
            </div>
          )}
          <div className="saveRow">
            <button
              onClick={() => run("Saving", save)}
              disabled={!!busy || service === undefined}
            >
              <Save />
              {busy === "Saving" ? "Saving…" : "Save version"}
            </button>
            <small>{saved || "Unsaved"}</small>
          </div>
        </aside>
        <main>
          <div className="tools row">
            <span>
              <BookOpen />
              {designing && !plan
                ? "Source preview"
                : pages.length * 2 + (plan?.feature ? 2 : 0) + " pages"}
            </span>
            <div className="actions">
              {!designing && (sample || trial || service?.explore) && (
                <button
                  className="compareBtn"
                  onClick={() => {
                    message("");
                    open("Explore directions");
                  }}
                >
                  <Sparkles />
                  Explore
                </button>
              )}
              {(!designing || plan) &&
                (service?.storyboard || plan || sample) && (
                  <button
                    className="storyboardBtn"
                    onClick={() => {
                      message("");
                      if (!service?.model && sample && !plan)
                        previewPlan(orbit);
                      open("Storyboard");
                    }}
                  >
                    <BookOpen />
                    Storyboard
                  </button>
                )}
              {!designing && (
                <button className="storyboardBtn" onClick={compare}>
                  <Columns2 />
                  Compare designs
                </button>
              )}
              <button
                aria-label={focus ? "Exit focus" : "Focus preview"}
                onClick={() => expand(!focus)}
              >
                {focus ? <Minimize2 /> : <Maximize2 />}
              </button>
            </div>
          </div>
          <div className="stage">{spread(index)}</div>
          <div className="controls">
            <button
              aria-label="Previous spread"
              disabled={!index}
              onClick={() => go(index - 1)}
            >
              <ChevronLeft />
            </button>
            <span aria-live="polite">
              Spread {index + 1} / {pages.length}
            </span>
            <button
              aria-label="Next spread"
              disabled={index === pages.length - 1}
              onClick={() => go(index + 1)}
            >
              <ChevronRight />
            </button>
          </div>
          <div className="film">
            {pages.map((_, i) => (
              <button
                key={i}
                aria-label={"Spread " + (i + 1)}
                aria-pressed={i === index}
                onClick={() => go(i)}
              >
                {spread(i)}
              </button>
            ))}
          </div>
        </main>
      </div>
      <dialog
        className={
          (panel === "Visual review" && (art || demoReview)) ||
          (panel === "Explore directions" && gallery) ||
          panel === "Compose type" ||
          panel === "Compare designs" ||
          (panel === "Storyboard" && (pending || plan))
            ? "wide"
            : ""
        }
        ref={dialog}
        onCancel={(e) => {
          if (busy) e.preventDefault();
          else open("");
        }}
      >
        <div className="row">
          <h2>{panel}</h2>
          <button disabled={!!busy} aria-label="Close" onClick={() => open("")}>
            <X />
          </button>
        </div>
        {notice && (
          <p role="alert" className="notice">
            {notice}
          </p>
        )}
        {panel === "Compose type" ? (
          <TypeEditor
            source={concepts[large]}
            page={page}
            title={heading}
            back={() => open("Compare designs")}
            busy={!!busy}
            save={(c) => run("Saving", () => selectDesign(c))}
          />
        ) : panel === "Visual review" ? (
          <Refine
            book={book}
            plan={plan}
            choices={choices}
            review={art || demoReview}
            service={service}
            busy={busy}
            start={() => run("Reviewing", () => generate("refine"))}
            redesign={(brief) =>
              run("Designing", () => generate("redesign", brief))
            }
            save={(indices, option) =>
              run("Saving", () => applyEdits(indices, option))
            }
          />
        ) : panel === "Explore directions" ? (
          <Explore
            book={book}
            trial={gallery}
            example={example}
            refs={bookRefs}
            service={service}
            busy={busy}
            ready={existingEdition}
            build={(brief) =>
              run("Exploring", () => generate("explore", brief))
            }
            judge={() => run("Comparing", () => generate("judge"))}
            finish={(i) => {
              const edition = existingEdition(i);
              setTrial(gallery);
              if (!edition)
                return run("Finishing", () => generate("complete", i));
              previewPlan(edition);
              open("Storyboard");
            }}
          />
        ) : panel === "Storyboard" ? (
          <Storyboard
            book={book}
            example={
              sample && !plan && !pending ? () => previewPlan(orbit) : null
            }
            plan={pending || plan}
            photoBook={designing}
            progress={progress}
            active={!pending && !!plan}
            review={
              !(pending || plan)?.feature?.directed &&
              (art || demoReview || (service?.refine && service.model))
                ? () => open("Visual review")
                : null
            }
            refs={bookRefs}
            busy={busy}
            service={service}
            choices={choices}
            visit={(i) => {
              go(i);
              open("");
            }}
            build={(writing, review) =>
              run("Planning", () => generate("book", { writing, review }))
            }
            proofInk={
              service?.inkProof
                ? () =>
                    run("Checking ink", async () => {
                      const answer = await fetch("/api/ink-proof", {
                        method: "POST",
                        headers: {
                          "X-Atelier": "studio",
                          "Content-Type": "application/json",
                        },
                        body: JSON.stringify(pending || plan),
                      });
                      if (!answer.ok) throw Error("Could not check lettering.");
                      previewPlan(await answer.json());
                    })
                : null
            }
            edit={previewPlan}
            download={service ? () => download(pending) : null}
            apply={() => run("Saving", applyPlan)}
          />
        ) : panel === "Saved books" ? (
          <>
            <p>
              {service
                ? "Versions are saved on this computer in the studio database."
                : "Versions are saved in this browser."}
            </p>
            <button
              className="version"
              disabled={!!busy}
              onClick={() => run("Loading", () => restore("short-example"))}
            >
              <span>
                Ten words to a book <small>· Free example</small>
              </span>
              <span>Explore →</span>
            </button>
            <button
              className="version"
              disabled={!!busy}
              onClick={() => run("Loading", () => restore("auto-example"))}
            >
              <span>
                Orbit · AI edition <small>· Free example</small>
              </span>
              <span>Open →</span>
            </button>
            {service?.wonderla && (
              <button
                className="version"
                disabled={!!busy}
                onClick={() => run("Loading", () => restore())}
              >
                <span>
                  Wonderla <small>· Original material</small>
                </span>
                <span>5 photos →</span>
              </button>
            )}
            {shelf.map((v) => (
              <button
                className="version"
                key={v.id}
                disabled={!!busy}
                onClick={() => run("Loading", () => restore(v.id))}
              >
                <span>
                  {v.title} · v{v.id}
                </span>
                <small>
                  {v.state && v.state + " · "}
                  {new Date(
                    v.saved.includes("T")
                      ? v.saved
                      : v.saved.replace(" ", "T") + "Z",
                  ).toLocaleString()}
                </small>
              </button>
            ))}
            {!shelf.length && !busy && (
              <p>Use Save version to keep a copy of this book.</p>
            )}
          </>
        ) : panel === "Compare designs" ? (
          <>
            <div className="row">
              <p role="status">
                Spread {index + 1} ·{" "}
                {busy
                  ? busy + "… Reopen this version in Books to resume."
                  : runs[index] && service
                    ? "Selecting a design saves a new version."
                    : service?.model
                      ? "Click a preview to enlarge it or request a visual critique."
                      : "Choose a layout, then save a version to keep it."}
              </p>
              {large !== null && (
                <div className="controls">
                  <button onClick={() => zoom(null)}>Show all</button>
                </div>
              )}
            </div>
            {review && (
              <div className="proofReport">
                <div className="row">
                  <strong>
                    {runs[index].model === "Local proof"
                      ? "Local review"
                      : "Visual critique"}
                  </strong>
                  <button
                    onClick={() => {
                      zoom(null);
                      showAll(!allDirections);
                    }}
                  >
                    {allDirections ? "Review only" : "All directions"}
                  </button>
                </div>
                <p>{review}</p>
              </div>
            )}
            <div className="comparisons">
              {concepts.map((c, n) => {
                if (large !== null && large !== n) return null;
                const active =
                  JSON.stringify(choices[index]) === JSON.stringify(c);
                return (
                  <div className={"option " + (active ? "active" : "")} key={n}>
                    <button
                      aria-label={"Inspect " + c.name}
                      onClick={() => zoom(large === null ? n : null)}
                    >
                      <Scene scene={c} page={page} title={heading} />
                    </button>
                    <div className="row">
                      <h3>{c.name}</h3>
                      <button
                        disabled={!!busy}
                        aria-label={"Use " + c.name}
                        onClick={() => run("Saving", () => selectDesign(c))}
                      >
                        {active ? "Selected" : "Use design"}
                      </button>
                    </div>
                    <p>
                      {n < (runs[index]?.designs.length || 0)
                        ? review
                          ? n === 0
                            ? "Original"
                            : "Revision"
                          : "AI"
                        : c === page.scene
                          ? "Book"
                          : "Local"}{" "}
                      · {c.reason}
                    </p>
                    {runs[index]?.checks?.[n]?.length > 0 && (
                      <details>
                        <summary>Print measurements</summary>
                        {runs[index].checks[n].map((m) => (
                          <p key={m.index + "-" + m.run}>
                            {m.kind} · {m.ratio.toFixed(1)}× contrast · {m.size}{" "}
                            px at 1500 px{m.overflow ? " · overflow" : ""}
                          </p>
                        ))}
                      </details>
                    )}
                    {c.layers.some((l) => l.kind === "title") && (
                      <button
                        className="proofButton"
                        disabled={!!busy}
                        onClick={() => {
                          zoom(n);
                          open("Compose type");
                        }}
                      >
                        Compose type
                      </button>
                    )}
                    {service?.proof && !c.directed && (
                      <button
                        disabled={!!busy}
                        className="proofButton"
                        aria-label={"Check " + c.name}
                        onClick={() =>
                          run("Checking", () => generate("local", c))
                        }
                      >
                        Check & fit locally
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
            {large !== null &&
            !concepts[large]?.directed &&
            service?.proof &&
            service?.model ? (
              <div className="aiRow">
                <p>
                  Send this proof, spread content and reference previews to
                  Terra for a visual critique and one revision. Paid request.
                </p>
                <button
                  disabled={!!busy}
                  className="solid"
                  onClick={() =>
                    run("Reviewing", () =>
                      generate("critique", concepts[large]),
                    )
                  }
                >
                  <Sparkles />
                  {busy ? busy + "…" : "Critique & refine"}
                </button>
              </div>
            ) : service?.model ? (
              <>
                <div className="aiRow">
                  <div className="refRow">
                    {inspiration.map((r) => (
                      <img
                        key={r.id}
                        src={"/api/references/" + r.id}
                        alt={r.title}
                        title={r.title}
                      />
                    ))}
                  </div>
                  <p>
                    Send this spread’s text
                    {page.second
                      ? " and both photo previews"
                      : page.img
                        ? " and photo preview"
                        : ""}{" "}
                    plus {inspiration.length} references to OpenAI for two new
                    designs. {service.model} · {service.effort} reasoning.
                  </p>
                  <button
                    className="solid"
                    disabled={!!busy}
                    onClick={() => run("Designing", generate)}
                  >
                    <Sparkles />
                    {busy ? busy + "…" : "Generate pair"}
                  </button>
                </div>
                <details className="cost">
                  <summary>
                    Cost & recovery ·{" "}
                    {allowSol ? "Sol fallback enabled" : "Terra only"}
                  </summary>
                  <p>
                    Terra costs ${service.inputRate} input and $
                    {service.outputRate} output per million tokens. One retry
                    for a temporary rate limit or service outage. At most two
                    attempts total.
                  </p>
                  <label>
                    <input
                      type="checkbox"
                      checked={allowSol}
                      disabled={!!busy}
                      onChange={(e) => setSol(e.target.checked)}
                    />{" "}
                    Allow one paid Sol attempt if Terra returns an invalid pair
                  </label>
                  <p>
                    {service.fallback} costs ${service.fallbackRates[0]} input
                    and ${service.fallbackRates[1]} output per million tokens.
                    The book is saved locally before generation.
                  </p>
                </details>
              </>
            ) : (
              <p>
                Local designs only. Start the full studio with a server API key
                for AI directions.
              </p>
            )}
          </>
        ) : panel === "Inspiration" ? (
          <>
            <p>
              {refs.length
                ? refs.length +
                  " visual references. Pin up to three favorites to guide the next AI generation."
                : "Open the local React server to browse the reference collection."}
            </p>
            <div className="gallery">
              {[...refs]
                .sort(
                  (a, b) =>
                    Number(pins.includes(b.id)) - Number(pins.includes(a.id)),
                )
                .map((r) => (
                  <article key={r.id}>
                    <button
                      aria-pressed={pins.includes(r.id)}
                      onClickCapture={dirty}
                      onClick={() =>
                        pin(
                          pins.includes(r.id)
                            ? pins.filter((p) => p !== r.id)
                            : [...pins, r.id].slice(-3),
                        )
                      }
                    >
                      <img src={"/api/references/" + r.id} alt={r.title} />
                      {pins.includes(r.id) ? <Check /> : <Plus />}
                      {r.title}
                    </button>
                    <p>{r.observation}</p>
                    <a href={r.source_url} target="_blank" rel="noreferrer">
                      {r.publication}
                      <ArrowUpRight />
                    </a>
                  </article>
                ))}
            </div>
          </>
        ) : (
          <>
            <p>
              {service
                ? "Local studio · SQLite storage"
                : "Browser studio · Local storage"}{" "}
              · {service?.model ? "AI key configured" : "Local designs only"}
            </p>
            {plan && (
              <details open>
                <summary>Book direction · {plan.concept}</summary>
                <p>{plan.direction}</p>
                <p>
                  {plan.model} · {plan.input} input and {plan.output} output
                  tokens · ${plan.estimate.toFixed(4)} estimated
                </p>
              </details>
            )}
            {Object.entries(runs).map(([k, r]) => (
              <details key={k}>
                <summary>
                  Spread {Number(k) + 1} · {r.model}
                </summary>
                <p>
                  {r.input} input tokens · {r.output} output tokens · estimated
                  ${r.estimate.toFixed(4)} for this pair
                </p>
                {r.attempts?.map((a, n) => (
                  <p key={n}>
                    Attempt {n + 1} · {a.model} · {a.status}{" "}
                    {a.estimate != null && " · $" + a.estimate.toFixed(4)}
                  </p>
                ))}
                <p>References · {r.references.join(", ")}</p>
              </details>
            ))}
            <details open>
              <summary>Layout</summary>
              <p>
                {plan ? (
                  plan.spreads[index].purpose
                ) : (
                  <>
                    {" "}
                    {choices[index]?.name || style} · {pages.length} spreads.
                    Each paragraph starts a spread. Long paragraphs split at up
                    to 230 characters. Photos follow upload order. Photo essay
                    pairs extra images after the opener.
                  </>
                )}
              </p>
            </details>
            <details>
              <summary>Rendering</summary>
              <p>
                React and CSS render the same spreads for preview and landscape
                printing. Enable background graphics in the print dialog. Check
                crops and text fit before printing.
              </p>
            </details>
            <details>
              <summary>Sources</summary>
              <p>
                Sample imagery from the scikit-image collection. Reference
                images are for study only. Open Inspiration for source links.
              </p>
            </details>
          </>
        )}
      </dialog>
      <BookPrint
        pages={pages}
        title={title}
        style={style}
        choices={choices}
        feature={plan?.feature}
      />
    </>
  );
}
function spreadRenderer(pages, title, style, choices) {
  return (i) =>
    choices[i] || pages[i].scene || style === "Photo essay" ? (
      <Scene
        scene={choices[i] || pages[i].scene || essay(pages[i], i)}
        page={pages[i]}
        title={pages[i].heading || (i ? num(i + 1) : title)}
      />
    ) : (
      <Spread page={pages[i]} i={i} title={title} style={style} />
    );
}
function BookPrint({
  pages,
  title,
  style,
  choices = {},
  feature,
  reading = false,
}) {
  const spread = spreadRenderer(pages, title, style, choices);
  return feature ? (
    <FeaturePrint
      plan={{ feature, spreads: pages }}
      spread={spread}
      reading={reading}
    />
  ) : (
    <section className="print">
      {pages.map((_, i) => (
        <div key={i}>{spread(i)}</div>
      ))}
    </section>
  );
}
const proof = window.atelierProof;
createRoot(document.getElementById("root")).render(
  window.atelierBoards ? (
    window.atelierBoards.map((scene, i) => (
      <div key={i} style={{ width: scene.cover ? 600 : 1200 }}>
        <Artboard scene={scene} />
      </div>
    ))
  ) : window.atelierExport ? (
    <BookPrint {...window.atelierExport} reading />
  ) : proof ? (
    <Scene {...proof} />
  ) : (
    <App />
  ),
);
