// 캡처일정 서비스 워커
// - 홈 화면 설치(PWA)에 필요하다.
// - /share POST(공유받기)와 사진 올리기는 가로채거나 캐시하지 않는다.
// - 서버(PC)가 꺼져 있을 때 화면 이동하면 안내 문구를 보여 준다.

const OFFLINE_HTML = `<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0"><title>캡처일정</title></head>
<body style="font-family:system-ui,sans-serif;padding:24px;line-height:1.6">
<h1 style="font-size:20px">서버에 연결할 수 없어요</h1>
<p>PC에서 Flask와 ngrok이 켜져 있는지 확인한 뒤 다시 열어 주세요.</p>
</body></html>`;

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));

self.addEventListener('fetch', (event) => {
  const req = event.request;
  // POST(공유받기 /share, 사진 올리기 /upload, 수정·삭제)는 브라우저가 그대로 처리한다.
  if (req.method !== 'GET') return;
  // 화면 이동만 다룬다. 캐시는 쓰지 않는다.
  if (req.mode !== 'navigate') return;
  event.respondWith(
    fetch(req).catch(() => new Response(OFFLINE_HTML, {
      status: 503,
      headers: { 'Content-Type': 'text/html; charset=utf-8' },
    }))
  );
});
