navigator.serviceWorker?.register("sw.js");

// The home-screen app has no reload button. When it is reopened on a later day, look for the new brief.
const today = () => new Date(Date.now() + 5.5 * 3_600_000).toISOString().slice(0, 10); // in India
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && !document.querySelector("time").dateTime.startsWith(today())) location.reload();
});
