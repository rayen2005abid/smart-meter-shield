// Pilote Edge sans interface par le protocole DevTools (aucune dépendance).
import { spawn } from "node:child_process";
import { setTimeout as dormir } from "node:timers/promises";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
export async function ouvrir(url, { largeur = 1600, hauteur = 900, profil, port = 9333 }) {
  const proc = spawn(EDGE, ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${profil}`, "--no-first-run",
    "--enable-gpu", "--use-angle=d3d11", "--ignore-gpu-blocklist", "--allow-file-access-from-files", `--window-size=${largeur},${hauteur}`, "about:blank"], { stdio: "ignore" });
  let cible;
  for (let i = 0; i < 60 && !cible; i++) { await dormir(250); try { cible = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((c) => c.type === "page"); } catch {} }
  const ws = new WebSocket(cible.webSocketDebuggerUrl); await new Promise((r) => (ws.onopen = r));
  let n = 0; const attente = new Map(), messages = [];
  ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { attente.get(m.id)?.(m); attente.delete(m.id); }
    else if (m.method === "Runtime.exceptionThrown") messages.push(m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text);
    else if (m.method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(m.params.type)) messages.push(m.params.args.map((a) => a.value ?? a.description).join(" ").slice(0, 600)); };
  const envoyer = (method, params = {}) => new Promise((r) => { attente.set(++n, r); ws.send(JSON.stringify({ id: n, method, params })); });
  await envoyer("Runtime.enable"); await envoyer("Page.enable");
  await envoyer("Emulation.setDeviceMetricsOverride", { width: largeur, height: hauteur, deviceScaleFactor: 1, mobile: false });
  await envoyer("Page.navigate", { url });
  return { envoyer, messages, dormir,
    js: async (expression) => (await envoyer("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result?.result?.value,
    image: async (format = "png", quality) => Buffer.from((await envoyer("Page.captureScreenshot", { format, quality })).result.data, "base64"),
    fermer: async () => { envoyer("Browser.close"); await Promise.race([new Promise((r) => proc.once("exit", r)), dormir(3000)]); proc.kill(); } };
}
