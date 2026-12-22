// Bundle the sample and fonts for a file:// preview. Keep reference-only artwork on the local server.
import { readFileSync, writeFileSync, readdirSync } from "node:fs";
const read = (file) => readFileSync("dist/" + file, "utf8");
const uri = (file) =>
  "data:" +
  {
    woff2: "font/woff2",
    ttf: "font/ttf",
    woff: "font/woff",
    jpg: "image/jpeg",
    png: "image/png",
  }[file.split(".").pop()] +
  ";base64," +
  readFileSync("dist/" + file).toString("base64");
const files = readdirSync("dist/assets");
const css = read("assets/" + files.find((x) => x.endsWith(".css"))).replace(
  /url\(\/?(assets\/[^)]+)\)/g,
  (_, file) => "url(" + uri(file) + ")",
);
const script = read(
  "assets/" + files.find((x) => x.endsWith(".js")),
).replaceAll("</script", "<\\/script");
const photos = Object.fromEntries(
  readdirSync("dist/sample")
    .filter((x) => !x.endsWith("json"))
    .map((x) => ["/sample/" + x, uri("sample/" + x)]),
);
writeFileSync(
  "examples/atelier.html",
  read("index.html")
    .replace(/<script .*?<\/script>/, "")
    .replace(/<link rel="stylesheet"[^>]*>/, () => "<style>" + css + "</style>")
    .replace(
      "</body>",
      () =>
        "<script>window.sampleAssets=" +
        JSON.stringify(photos) +
        '</script><script type="module">' +
        script +
        "</script></body>",
    ),
);
