"use strict";

const CACHE_NAME = "kemet-pwa-shell-v7";

// كل ملفات الواجهة اللي بتتخزن للعمل أوفلاين. الفيديو الكبير مش منها:
// بيتخزن أول مرة يتشغّل بس، عشان التثبيت مايبقاش تقيل.
const SHELL_FILES = [
  "/",
  "/index.html",
  "/app.js",
  "/ui.js",
  "/styles.css",
  "/manifest.webmanifest",
  "/icons/icon-192.png",
  "/icons/icon-180.png",
  "/intro.js",
  "/media/intro-poster.jpg",
  "/media/intro.mp4",
  "/media/cleopatra-avatar-128.webp",
  "/media/cleopatra-portrait.webp",
  "/media/hieroglyph-tile.svg",
];

const PRECACHE = SHELL_FILES.filter((path) => path !== "/media/intro.mp4");

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key.startsWith("kemet-pwa-shell-") && key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== "GET") return;
  if (url.origin !== self.location.origin) return;

  // Never cache authenticated API responses or message data.
  if (url.pathname.startsWith("/api/")) return;

  event.respondWith(
    fetch(request)
      .then((response) => {
        if (response.ok && SHELL_FILES.includes(url.pathname)) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => {
            cache.put(request, copy);
          });
        }
        return response;
      })
      .catch(async () => {
        const cached = await caches.match(request);
        if (cached) return cached;

        if (request.mode === "navigate") {
          return (
            (await caches.match("/index.html")) ||
            new Response("KEMET is offline.", {
              status: 503,
              headers: { "Content-Type": "text/plain; charset=utf-8" },
            })
          );
        }

        return new Response("Offline", { status: 503 });
      })
  );
});