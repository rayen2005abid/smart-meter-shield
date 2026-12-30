/** Couleurs d'état pour le texte et les filets sur fond clair (contraste AA sur blanc). */
export const COULEUR_ETAT: Record<string, string> = {
  NORMAL: "#0b766f",
  SURVEILLANCE: "#1f5fbf",
  ALERTE: "#a85a00",
  CONFINEMENT: "#c02f21",
};
/** Mêmes états, version éclairée pour la carte de nuit (fond marine). */
export const COULEUR_ETAT_NUIT: Record<string, string> = {
  NORMAL: "#35d6c8",
  SURVEILLANCE: "#72a8ff",
  ALERTE: "#ffa23a",
  CONFINEMENT: "#ff5a4d",
};
export const ORDRE_ETATS = ["NORMAL", "SURVEILLANCE", "ALERTE", "CONFINEMENT"] as const;

export const COULEUR_DECISION: Record<string, string> = {
  accepte: "#0b766f",
  rejete: "#c02f21",
  gele: "#a85a00",
  quarantaine: "#0b766f",
};
