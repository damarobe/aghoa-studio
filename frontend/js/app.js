import { $, $$, api, meta, toast, el } from "./util.js";
import { NAME } from "./charts.js";
import * as simulate from "./simulate.js";
import * as theory from "./theory.js";
import * as race from "./race.js";
import * as study from "./study.js";
import * as neural from "./neural.js";

const PAGES = { simulate, theory, race, study, neural };
const main = $("#main");
let current, name;

async function go() {
  const [want, ...rest] = location.hash.slice(1).split("/");
  const next = PAGES[want] ? want : "simulate";
  if (next === name && current?.route) { current.route(rest); return; }
  current?.leave?.();
  name = next;
  $$(".bar nav a").forEach(a => a.getAttribute("href") === "#" + name ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  main.replaceChildren();
  window.scrollTo(0, 0);
  try { current = await PAGES[name].enter(main, rest) || {}; } catch (e) {
    main.replaceChildren(el(`<div class="page"><div class="empty"></div></div>`));
    $(".empty", main).textContent = e.message;
  }
}

async function engine() {
  const n = $("#engine");
  try {
    const e = await api("engine");
    n.className = "engine " + (e.ready ? "on" : e.error ? "off" : "");
    n.textContent = e.ready ? "Engine ready" : e.error ? "Engine failed" : `Compiling the engine, ${e.done} of ${e.total}`;
    if (e.error) toast(e.error);
    if (!e.ready && !e.error) setTimeout(engine, 1200);
  } catch (e) {
    n.className = "engine off";
    n.textContent = "Server stopped";
    setTimeout(engine, 4000);
  }
}

$("#theme").onclick = () => {
  const r = document.documentElement;
  r.dataset.theme = r.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem("theme", r.dataset.theme); } catch { /* private mode */ }
  current?.theme?.();
};

try {
  Object.assign(meta, await api("meta"));
  Object.assign(NAME, meta.algorithms);
  engine();
  await document.fonts.ready;
  addEventListener("hashchange", go);
  go();
} catch (e) {
  $("#engine").className = "engine off";
  $("#engine").textContent = "Server stopped";
  toast(e.message);
}
