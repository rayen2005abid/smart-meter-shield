/** Animation « l'installer sans rien casser » : observer, alerter, protéger, puis la panne. p : secondes depuis le début (31 s). */
import { borne, mel, ss } from "./outils.js";
const T1 = 3, T2 = 9, T3 = 16, T4 = 23, Y = 400, YC = 700, XS = 690, VIT = 330, X0 = 330, X1 = 1130;
const F = 'font-family="Readex Pro Variable"', G = 'font-family="Bricolage Grotesque Variable" font-weight="800"';
const txt = (x, y, t, n, c = "#fff", a = "middle", o = 1, f = F) => `<text x="${x}" y="${y}" font-size="${n}" fill="${c}" text-anchor="${a}" opacity="${borne(o)}" ${f}>${t}</text>`;
const bloc = (x, y, l, h, t, c) => `<rect x="${x - l / 2}" y="${y - h / 2}" width="${l}" height="${h}" rx="14" fill="#0f1d40" stroke="${c}" stroke-width="3"/>` + txt(x, y + 8, t, 25);
const vu = (p, a, b, d = 0.5) => borne(Math.min((p - a) / d, (b - p) / d));
const maison = (x, y, c) => `<path d="M${x - 17} ${y + 16}v-20l17-15 17 15v20z" fill="${c}"/>`;
export function deploiement(p) {
  const etape = p < T2 ? 1 : p < T3 ? 2 : 3, panne = p >= T4, sur = ss(T2 - 0.2, T2 + 0.9, p), ys = mel(560, Y, sur), ap = ss(1.2, 2.6, p); let s = "";
  // titres
  s += txt(110, 158, "L’installer sans rien casser", 62, "#fff", "start", vu(p, 0.2, T1 + 0.1), G) + txt(112, 208, "Notre proposition : trois étapes, un quartier à la fois.", 31, "#ffd48a", "start", vu(p, 0.7, T1 + 0.1));
  for (const [a, b, n, t, d] of [[T1, T2, 1, "Observer", "Le Shield reçoit une copie des ordres. Il ne bloque rien."], [T2, T3, 2, "Alerter", "Il signale ce qu’il aurait bloqué. La STEG vérifie les fausses alertes."], [T3, T4, 3, "Protéger", "Il bloque dans une zone pilote, puis on étend."]]) { const o = vu(p, a + 0.1, b + 0.1); s += txt(106, 208, n, 130, "#48e0ea", "start", o, G) + txt(205, 158, t, 62, "#fff", "start", o, G) + txt(207, 208, d, 31, "#d5e3ee", "start", o); }
  s += txt(110, 158, "Et si le Shield tombe en panne ?", 62, "#fff", "start", vu(p, T4 + 0.1, 40), G) + txt(112, 208, "Les foyers gardent l’électricité : le courant ne passe pas par le Shield.", 31, "#ffc766", "start", vu(p, T4 + 2.2, 40));
  let d = "";
  // chemin des ordres et chemin du courant
  d += `<path d="M${X0} ${Y}H${X1}" stroke="#5f86c8" stroke-width="5"/>` + txt(X0 + 14, Y - 22, "les ordres", 25, "#a9c4f5", "start");
  d += `<path d="M${X0} ${YC}H1390V${Y + 130}" fill="none" stroke="#ffc65c" stroke-width="7"/><path d="M${X0} ${YC}H1390V${Y + 130}" fill="none" stroke="#fff6dc" stroke-width="7" stroke-dasharray="16 44" stroke-dashoffset="${-p * 150}"/>` + txt(X0 + 14, YC - 22, "le courant", 25, "#ffd48a", "start");
  d += bloc(210, Y, 240, 92, "Centre STEG", "#5f86c8") + bloc(210, YC, 240, 92, "Électricité", "#ffc65c") + bloc(1170, Y, 130, 92, "Relais", "#5f86c8");
  // quatre quartiers : la zone pilote d'abord
  [[1315, Y - 75], [1465, Y - 75], [1315, Y + 60], [1465, Y + 60]].forEach(([x, y], i) => { const on = panne ? 0 : ss(T3 + 1.2 + (i ? 1.6 + i * 0.75 : 0), T3 + 1.8 + (i ? 1.6 + i * 0.75 : 0), p); d += `<rect x="${x - 66}" y="${y - 50}" width="132" height="110" rx="14" fill="#0f1d40" stroke="${on > 0.5 ? "#35d6c8" : "#34486f"}" stroke-width="${3 + on * 3}"/>`; for (const [u, v] of [[-32, -20], [12, -20], [-32, 26], [12, 26]]) d += maison(x + u + 10, y + v, "#ffc65c"); });
  d += txt(1315, Y - 140, "zone pilote", 25, "#7ff0e4", "middle", vu(p, T3 + 1.3, T4));
  // copie des ordres (étape 1)
  d += `<path d="M${XS} ${Y}V${ys - 62}" stroke="#48e0ea" stroke-width="4" stroke-dasharray="9 9" opacity="${(1 - sur) * ss(T1, T1 + 0.6, p)}"/>` + txt(XS + 20, Y + 66, "copie", 25, "#7ff0e4", "start", (1 - sur) * ss(T1, T1 + 0.6, p));
  // ordres en route : un sur cinq est suspect
  for (let i = 0; i < 70; i++) { const a = -1 + i * 0.44, u = p - a, x = X0 + u * VIT, mal = i % 5 === 3; const ta = a + (XS - X0) / VIT; if (u < 0) continue;
    if (ta > T4) { const rang = Math.max(0, Math.round((ta - T4) / 0.44 - 0.5)); if (rang < 9) d += `<circle cx="${Math.min(x, XS - 88 - rang * 27)}" cy="${Y}" r="11" fill="${panne ? "#8a9cc4" : mal ? "#ff5a4d" : "#8fc0ff"}"/>`; continue; }
    const bloque = mal && ta >= T3 + 0.4, c = mal ? "#ff5a4d" : "#8fc0ff", copie = ta < T2 && ta > T1;
    if (bloque && x > XS - 74) { const k = borne((x - XS + 74) / 190); if (k < 1) d += `<circle cx="${XS - 74}" cy="${Y - k * 70}" r="${11 + k * 9}" fill="${c}" opacity="${1 - k}"/>`; } else if (x < X1 - 20) d += `<circle cx="${x}" cy="${Y}" r="11" fill="${c}"/>`;
    if (copie && x > XS && x < XS + 110) d += `<circle cx="${XS}" cy="${mel(Y, ys - 62, (x - XS) / 110)}" r="8" fill="${c}" opacity=".85"/>`;
    if (mal && ta >= T2 + 0.6 && ta < T3 && x > XS && x < X1) d += txt(Math.min(x, X1 - 150), Y - 48, "aurait été bloqué", 23, "#ff9d94", "middle", vu(x, XS, X1, 60)); }
  // le Shield
  const c = panne ? "#7a86a3" : "#35d6c8", o = ss(T1 - 0.4, T1 + 0.3, p); d += `<g opacity="${o}" transform="translate(${XS} ${ys})"><path d="M0-66 57-33V33L0 66-57 33V-33z" fill="${panne ? "#1b2338" : "#0b4b55"}" stroke="${c}" stroke-width="5"/>` + txt(0, 9, "Shield", 26, panne ? "#aab3ca" : "#fff") + (panne ? `<path d="M34-66l34 34M68-66l-34 34" stroke="#ff5a4d" stroke-width="8" stroke-linecap="round"/>` : "") + "</g>";
  // vérification humaine (étape 2)
  const v = vu(p, T2 + 2.4, T3); d += `<g opacity="${v}"><rect x="455" y="510" width="470" height="118" rx="14" fill="#0f1d40" stroke="#ffc65c" stroke-width="3"/>` + txt(480, 552, "✓  vraie anomalie", 24, "#7ff0b6", "start", ss(T2 + 3, T2 + 3.4, p)) + txt(480, 600, "✕  fausse alerte : on ajuste le réglage", 24, "#ffd48a", "start", ss(T2 + 4.2, T2 + 4.6, p)) + "</g>";
  const q = vu(p, T4 + 4, 40); d += txt(800, 805, "Seuls les ordres à distance attendent. Un Shield de secours et une procédure d’urgence sont prévus.", 28, "#d5e3ee", "middle", q);
  return `<svg viewBox="0 0 1600 900">${s}<g opacity="${ap}">${d}</g></svg>`;
}
