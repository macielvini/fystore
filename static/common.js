// shared by all pages
const $ = s => document.querySelector(s);
const el = (tag, text = '', props = {}) => Object.assign(document.createElement(tag), { textContent: text, ...props });

// hot reload (dev): reloads the page when the code changes
let seen;
setInterval(async () => {
  try {
    const v = await (await fetch('/api/version')).text();
    if (seen && v !== seen) location.reload();
    seen = v;
  } catch {} // server restarting
}, 1000);
