import { useState } from "react";
import { heureTexte } from "./textes";

export interface Serie { nom: string; valeurs: (number | null)[]; couleur: string; epaisse?: boolean; aire?: boolean }

/** Courbe d'une journée (96 quarts d'heure) avec lecture au survol. */
export function Courbe({ series, format, haut = 120, repere, titre }: {
  series: Serie[]; format: (v: number) => string; haut?: number; repere?: number; titre: string;
}) {
  const [survol, setSurvol] = useState<number | null>(null);
  const L = 400, n = series[0].valeurs.length, max = Math.max(1, ...series.flatMap((s) => s.valeurs.map((v) => v ?? 0))) * 1.08;
  const x = (i: number) => (i / (n - 1)) * L, y = (v: number) => haut - (v / max) * haut;
  const trace = (vs: (number | null)[]) => { let leve = true; return vs.map((v, i) => { if (v === null) { leve = true; return ""; } const p = `${leve ? "M" : "L"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`; leve = false; return p; }).join(""); };
  const ligne = survol ?? repere;
  return (
    <figure className="courbe">
      <div className="legende">{series.map((s) => (
        <span key={s.nom}><i style={{ background: s.couleur }} />{s.nom}{survol !== null && s.valeurs[survol] !== null && <b> {format(s.valeurs[survol]!)}</b>}</span>
      ))}{survol !== null && <span className="instant">{heureTexte(survol)}</span>}</div>
      <svg viewBox={`0 0 ${L} ${haut}`} preserveAspectRatio="none" style={{ height: haut }} role="img" aria-label={titre}
        onPointerMove={(e) => { const b = e.currentTarget.getBoundingClientRect(); setSurvol(Math.max(0, Math.min(n - 1, Math.round(((e.clientX - b.left) / b.width) * (n - 1))))); }}
        onPointerLeave={() => setSurvol(null)}>
        {[0.25, 0.5, 0.75].map((g) => <line key={g} x1={g * L} x2={g * L} y1="0" y2={haut} className="grille" />)}
        {series.map((s) => <g key={s.nom}>
          {s.aire && <path d={`${trace(s.valeurs)}L${L} ${haut}L0 ${haut}Z`} fill={s.couleur} opacity="0.16" />}
          <path d={trace(s.valeurs)} fill="none" stroke={s.couleur} strokeWidth={s.epaisse ? 2.5 : 2} vectorEffect="non-scaling-stroke" strokeLinejoin="round" /></g>)}
        {ligne !== undefined && <line x1={x(ligne)} x2={x(ligne)} y1="0" y2={haut} className="repere" />}
      </svg>
      <div className="axe" aria-hidden="true"><span>0 h</span><span>6 h</span><span>12 h</span><span>18 h</span><span>24 h</span></div>
    </figure>
  );
}
