self.addEventListener('install', (event) => {
  console.log('Service Worker installing.');
});

self.addEventListener('activate', (event) => {
  console.log('Service Worker activated.');
});

self.addEventListener('fetch', (event) => {
  // We do not cache POST requests to /share as per SPEC.md
  if (event.request.method === 'POST' && event.request.url.includes('/share')) {
    return;
  }
  // Basic fetch handling
  event.respondWith(fetch(event.request));
});