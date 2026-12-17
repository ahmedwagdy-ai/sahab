// Sahab browser extension - hands the current link to the Sahab app on this PC
// through the sahab:// protocol. No network requests, no remote code, no storage.
"use strict";

const api = globalThis.browser || globalThis.chrome;
const MENU_ID = "sahab-download";

function isHttp(u) {
  return typeof u === "string" && /^https?:\/\//i.test(u);
}

// linkUrl -> srcUrl (only real http(s), never blob:/data:) -> pageUrl -> tab.url
function resolveUrl(info, tab) {
  const cands = [];
  if (info) cands.push(info.linkUrl, info.srcUrl, info.pageUrl, info.frameUrl);
  if (tab) cands.push(tab.url, tab.pendingUrl);
  for (const u of cands) if (isHttp(u)) return u;
  return "";
}

function flash(tab, text) {
  try {
    const opts = { text: text };
    if (tab && tab.id !== undefined) opts.tabId = tab.id;
    api.action.setBadgeBackgroundColor({ color: "#b91c1c" });
    api.action.setBadgeText(opts);
    setTimeout(() => {
      const clr = { text: "" };
      if (opts.tabId !== undefined) clr.tabId = opts.tabId;
      api.action.setBadgeText(clr);
    }, 2500);
  } catch (e) { /* badge is cosmetic */ }
}

function sendToSahab(info, tab) {
  const u = resolveUrl(info, tab);
  if (!u) { flash(tab, "!"); return; }
  const target = "sahab://add?url=" + encodeURIComponent(u);
  if (tab && tab.id !== undefined && tab.id >= 0) {
    // The browser shows its one-time "Open Sahab?" prompt; the page itself stays as it is.
    api.tabs.update(tab.id, { url: target });
  } else {
    api.tabs.create({ url: target });
  }
}

function buildMenu() {
  api.contextMenus.removeAll(() => {
    api.contextMenus.create({
      id: MENU_ID,
      title: api.i18n.getMessage("menuTitle") || "Download with Sahab",
      contexts: ["page", "link", "video", "audio"]
    });
  });
}

api.runtime.onInstalled.addListener(buildMenu);
if (api.runtime.onStartup) api.runtime.onStartup.addListener(buildMenu);

api.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId === MENU_ID) sendToSahab(info, tab);
});

api.action.onClicked.addListener((tab) => sendToSahab(null, tab));
