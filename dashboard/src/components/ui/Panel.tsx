import type { ReactNode } from "react";

/** Section de l'interface : titre bleu souligné d'un filet doré, comme dans les documents du challenge. */
export function Panel({ titre, droite, children, className = "", id }: {
  titre: string; droite?: ReactNode; children: ReactNode; className?: string; id?: string;
}) {
  return (
    <section aria-labelledby={id} className={`px-5 py-4 ${className}`}>
      <div className="mb-3 flex items-baseline justify-between gap-3 border-b border-or pb-1.5">
        <h2 id={id} className="titre text-[17px] font-semibold text-bleu">{titre}</h2>
        {droite}
      </div>
      {children}
    </section>
  );
}

export function Bouton({ children, onClick, disabled, variante = "base", className = "", titre, type = "button", ...rest }: {
  children: ReactNode; onClick?: () => void; disabled?: boolean; titre?: string; type?: "button" | "submit";
  variante?: "base" | "principal" | "discret" | "marine"; className?: string; "aria-pressed"?: boolean;
}) {
  const styles = {
    base: "border border-filet bg-surface hover:bg-surface-haut",
    principal: "border border-bleu bg-bleu text-white hover:brightness-110",
    discret: "border border-transparent text-bleu hover:bg-bleu-doux",
    marine: "border border-white/30 bg-white/5 text-white hover:bg-white/15",
  }[variante];
  return (
    <button type={type} onClick={onClick} disabled={disabled} title={titre}
      className={`rounded-champ px-3 py-1.5 text-sm font-semibold transition-colors disabled:opacity-40 ${styles} ${className}`}
      {...rest}>{children}</button>
  );
}
