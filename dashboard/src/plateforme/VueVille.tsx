import { useEffect, useRef, type ReactNode } from "react";
import type { Monde } from "./donnees";
import { quartier } from "./textes";
import { creerVille, type Ville } from "./ville";

/** Monte la ville 3D et place les noms des quartiers par-dessus. */
export function VueVille({ monde, shield, clair, prete, surCompteur, surQuartier, etiquette, titre }: {
  monde: Monde; shield: boolean; clair?: boolean; prete: (v: Ville | null) => void; surCompteur?: (i: number | null) => void;
  surQuartier?: (z: number) => void; etiquette?: (z: number) => ReactNode; titre: string;
}) {
  const hote = useRef<HTMLDivElement>(null), noms = useRef<(HTMLButtonElement | null)[]>([]);
  const rappels = useRef({ surCompteur, prete }); rappels.current = { surCompteur, prete };
  useEffect(() => {
    const v = creerVille(hote.current!, {
      compteurs: monde.compteurs, shield, clair, surCompteur: (i) => rappels.current.surCompteur?.(i),
      surImage: (ps) => ps.forEach((p, k) => { const e = noms.current[k]; if (e) e.style.transform = `translate(${k === 1 ? "-35%,45%" : "-50%,-100%"}) translate(${p.x.toFixed(1)}px,${p.y.toFixed(1)}px)`; }),
    });
    rappels.current.prete(v);
    return () => { rappels.current.prete(null); v.detruire(); };
  }, [monde, shield, clair]);
  return (
    <div className={`vue ${clair ? "claire" : ""}`}>
      <div className="toile" ref={hote} role="img" aria-label={titre} />
      {monde.zones.map((z, k) => (
        <button key={z.id} ref={(e) => { noms.current[k] = e; }} className="nom" onClick={() => surQuartier?.(k)}>{quartier(z.id)}{etiquette && <small>{etiquette(k)}</small>}</button>
      ))}
    </div>
  );
}
