/* Golden Bite Progressive Web App Service Worker */
const CACHE_NAME = "goldenbite-static-v12";
const OFFLINE_URL = "/offline/";

const PRECACHE_ASSETS = [
  OFFLINE_URL,
  "/",
  "/manifest.webmanifest",
  "{{ css_url }}",
  "{{ js_url }}",
  "{{ icon_192_url }}",
  "{{ icon_512_url }}"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key !== CACHE_NAME)
            .map((key) => caches.delete(key))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") {
    return;
  }

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) {
    return;
  }

  // Never cache admin, billing, forms, or submission receipts
  if (
    url.pathname.startsWith("/admin/") ||
    url.pathname.startsWith("/billing/") ||
    url.pathname.startsWith("/menu/order/") ||
    url.pathname.startsWith("/menu/search/") ||
    url.pathname.startsWith("/menu/quick-update/") ||
    url.pathname.startsWith("/reservation/") ||
    url.pathname.startsWith("/contact/") ||
    url.pathname.startsWith("/thank-you/")
  ) {
    return;
  }

  // HTML navigations: network-first with cache fallback and /offline/ page
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response && response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return response;
        })
        .catch(() =>
          caches
            .match(request)
            .then((cached) => cached || caches.match(OFFLINE_URL))
        )
    );
    return;
  }

  // Static & media assets: stale-while-revalidate
  if (
    url.pathname.startsWith("/static/") ||
    url.pathname.startsWith("/media/")
  ) {
    event.respondWith(
      caches.match(request).then((cached) => {
        const networkFetch = fetch(request)
          .then((response) => {
            if (response && response.ok) {
              const copy = response.clone();
              caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
            }
            return response;
          })
          .catch(() => cached);

        return cached || networkFetch;
      })
    );
  }
});
