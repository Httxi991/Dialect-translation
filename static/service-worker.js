const CACHE='mufassih-shell-v2';
const SHELL=['/desktop','/mobile','/static/styles.css','/static/js/app.js','/static/js/api.js','/static/js/ui.js','/static/js/activities.js','/static/js/voice.js','/static/js/writing.js','/static/icons/icon-192.png','/static/icons/icon-512.png','/manifest.json'];
self.addEventListener('install',event=>{event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(SHELL)).then(()=>self.skipWaiting()));});
self.addEventListener('activate',event=>{event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('mufassih-shell-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));});
self.addEventListener('fetch',event=>{
 const url=new URL(event.request.url);
 // Never cache private profiles, answers, prompts, generated content or mutations.
 if(url.origin!==self.location.origin||event.request.method!=='GET'||url.pathname.startsWith('/api/'))return;
 if(!SHELL.includes(url.pathname)&&url.pathname!=='/')return;
 event.respondWith(fetch(event.request).then(response=>{
  if(response.ok&&SHELL.includes(url.pathname)){const copy=response.clone();event.waitUntil(caches.open(CACHE).then(cache=>cache.put(event.request,copy)));}return response;
 }).catch(async()=>{const cached=await caches.match(event.request);if(cached)return cached;if(event.request.mode==='navigate')return (await caches.match('/mobile'));return new Response('Offline',{status:503});}));
});
