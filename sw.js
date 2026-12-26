/* Cockpit BESS (PMS Sites) : service worker des notifications d'alarme (26.12.2026).
   Ne garde rien en cache : l'app est toujours lue en ligne, comme avant.
   Sert seulement à afficher les notifications (obligatoire sur iPhone) et à rouvrir l'app quand on touche une notification. */
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("notificationclick", e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({type: "window", includeUncontrolled: true}).then(l => {
    for (const c of l) if ("focus" in c) return c.focus();
    return self.clients.openWindow("./");
  }));
});
/* Préparé pour une notification envoyée par l'EMS (app fermée) : affiche le titre et le texte reçus. */
self.addEventListener("push", e => {
  let d = {}; try{ d = e.data ? e.data.json() : {}; }catch(x){ d = {body: e.data ? e.data.text() : ""}; }
  e.waitUntil(self.registration.showNotification(d.title || "Cockpit BESS : alarme", {body: d.body || "Ouvre l'app pour voir le site.", tag: d.tag || "alm", icon: "apple-touch-icon.png"}));
});
