// Keeps the last brief readable without a connection.
const CACHE = "sitrep";
const FILES = ["./", "style.css", "app.js", "manifest.webmanifest", "icons/icon-192.png"];
const PATIENCE = 4000; // ms to wait on a slow connection before showing the saved copy

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(FILES)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

self.addEventListener("fetch", (event) => {
  const { method, url } = event.request;
  if (method === "GET" && url.startsWith(self.registration.scope)) event.respondWith(freshest(event));
});

async function freshest(event) {
  const cache = await caches.open(CACHE);
  const address = event.request.url.split("?")[0];
  const saved = await cache.match(address);
  const update = fetch(event.request, { cache: "no-cache" }).then(async (response) => {
    if (response.ok) await cache.put(address, response.clone());
    return response.ok ? response : (saved ?? response);
  });
  event.waitUntil(update.catch(() => {}));
  if (!saved) return update;
  const slow = new Promise((resolve) => setTimeout(resolve, PATIENCE, saved));
  return Promise.race([update.catch(() => saved), slow]);
}
