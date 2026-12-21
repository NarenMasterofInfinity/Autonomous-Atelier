import { readFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";

const refs = JSON.parse(
  readFileSync(new URL("./references.json", import.meta.url)),
);
const images = new Map(
  refs.map((r) => [
    r.id,
    fileURLToPath(
      new URL("../data/references/" + r.id + ".jpg", import.meta.url),
    ),
  ]),
);
function library(server) {
  server.middlewares.use("/api/references", (req, res) => {
    const id = req.url.split("?")[0].slice(1);
    if (!id) {
      res.setHeader("Content-Type", "application/json");
      return res.end(
        JSON.stringify(refs.filter((r) => existsSync(images.get(r.id)))),
      );
    }
    const file = images.get(id);
    if (!file || !existsSync(file)) {
      res.statusCode = 404;
      return res.end();
    }
    res.setHeader("Content-Type", "image/jpeg");
    res.end(readFileSync(file));
  });
}
export default {
  server: {
    fs: {
      deny: [".env", ".env.*", "*.{crt,pem}", "**/.git/**", "**/.runtime/**"],
    },
  },
  plugins: [
    {
      name: "local-library",
      configureServer: library,
      configurePreviewServer: library,
    },
  ],
};
