/** Couleurs d'état pour le texte et les filets sur fond clair (contraste AA sur blanc). */
export const COULEUR_ETAT: Record<string, string> = {
  NORMAL: "#1f8a5b",
  SURVEILLANCE: "#2563c9",
  ALERTE: "#c96a00",
  CONFINEMENT: "#d7001a",
};
/** Mêmes états, version éclairée pour la carte de nuit (fond marine). */
export const COULEUR_ETAT_NUIT: Record<string, string> = {
  NORMAL: "#5fd6a4",
  SURVEILLANCE: "#72a8ff",
  ALERTE: "#ff9340",
  CONFINEMENT: "#ff5a6a",
};
export const ORDRE_ETATS = ["NORMAL", "SURVEILLANCE", "ALERTE", "CONFINEMENT"] as const;

export const COULEUR_DECISION: Record<string, string> = {
  accepte: "#1f8a5b",
  rejete: "#d7001a",
  gele: "#c96a00",
  quarantaine: "#0f7f86",
};
