export async function request(path, data) {
  const blob = data instanceof Blob;
  const res = await fetch(
    "/api/" + path,
    data === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "X-Atelier": "studio",
            "Content-Type": blob ? data.type : "application/json",
          },
          body: blob ? data : JSON.stringify(data),
        },
  );
  if (!res.headers.get("content-type")?.includes("application/json"))
    throw Error("Start the full studio with npm start to use this feature.");
  const result = await res.json();
  if (!res.ok)
    throw Error(
      typeof result.detail === "string"
        ? result.detail
        : "The studio could not process this request.",
    );
  return result;
}
export async function uploadLocal(p) {
  if (!p?.url.startsWith("blob:")) return p;
  const blob = await (await fetch(p.url)).blob();
  const { url } = await request("assets", blob);
  return { ...p, url };
}
// Standalone builds keep a local library in IndexedDB without a network connection.
function offline(mode, run) {
  return new Promise((resolve, reject) => {
    const opening = indexedDB.open("atelier-local", 1);
    opening.onupgradeneeded = () =>
      opening.result.createObjectStore("books", {
        keyPath: "id",
        autoIncrement: true,
      });
    opening.onerror = () => reject(Error("Local storage is unavailable."));
    opening.onsuccess = () => {
      const db = opening.result,
        tx = db.transaction("books", mode),
        op = run(tx.objectStore("books"));
      tx.oncomplete = () => {
        db.close();
        resolve(op.result);
      };
      tx.onabort = () => {
        db.close();
        reject(Error("Could not access saved books. Check browser storage."));
      };
    };
  });
}
export async function saveBook(snapshot, server) {
  const photos = await Promise.all(
    snapshot.book.photos.map(async (p) => {
      if (server) return uploadLocal(p);
      if (!p.url.startsWith("blob:")) return p;
      return { name: p.name, blob: await (await fetch(p.url)).blob() };
    }),
  );
  const data = { ...snapshot, book: { ...snapshot.book, photos } };
  if (server) return request("versions", data);
  const id = await offline("readwrite", (s) =>
    s.add({
      data,
      title: data.book.title || "Untitled",
      saved: new Date().toISOString(),
    }),
  );
  return { id };
}
export async function versions(server) {
  if (server) return request("versions");
  const all = await offline("readonly", (s) => s.getAll());
  return all.reverse().map(({ id, title, saved }) => ({ id, title, saved }));
}
export async function loadBook(id, server) {
  if (server) return request("versions/" + id);
  const { data } = await offline("readonly", (s) => s.get(id));
  data.book.photos = data.book.photos.map((p) =>
    p.blob ? { name: p.name, url: URL.createObjectURL(p.blob) } : p,
  );
  return data;
}
