// 웹페이지를 기기에 저장해 두어, 인터넷이 약해도 열리게 함 (체크 내용은 Firebase가 따로 저장)
const C = "dc-v17";
self.addEventListener("install", e => { self.skipWaiting(); e.waitUntil(caches.open(C).then(c => c.addAll(["./", "./index.html", "./manifest.json", "./icon-192.png"]))); });
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;
  const u = new URL(e.request.url);
  if (u.origin !== location.origin && u.hostname !== "www.gstatic.com") return;
  // 같은 사이트 파일은 브라우저 임시 저장(최대 10분)을 건너뛰고 항상 새로 확인 → 업데이트가 바로 들어옴
  const same = u.origin === location.origin;
  e.respondWith((same ? fetch(e.request.url, { cache: "no-cache" }) : fetch(e.request)).then(r => { const cp = r.clone(); caches.open(C).then(c => c.put(e.request, cp)); return r; })
    .catch(() => caches.match(e.request)));
});
