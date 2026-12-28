import type { EtatSysteme, EvenementAffiche } from "./api";

export type MessageFlux =
  | { type: "reprise"; donnees: { evenements: EvenementAffiche[]; etat: EtatSysteme } }
  | { type: "evenement"; donnees: EvenementAffiche }
  | { type: "etat"; donnees: EtatSysteme }
  | { type: "reinitialisation" }
  | { type: "scenario_debut"; donnees: { id: string; nom: string } }
  | { type: "scenario_fin"; donnees: unknown };

/** Connexion WebSocket avec reconnexion automatique (délai croissant, plafonné). */
export function ouvrirFlux(
  surMessage: (m: MessageFlux) => void,
  surStatut: (connecte: boolean) => void,
): () => void {
  let ws: WebSocket | null = null;
  let ferme = false;
  let essai = 0;
  let minuteur: ReturnType<typeof setTimeout> | undefined;

  const connecter = () => {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}/ws/evenements`);
    ws.onopen = () => { essai = 0; surStatut(true); };
    ws.onmessage = (e) => {
      try { surMessage(JSON.parse(e.data) as MessageFlux); } catch { /* message ignoré */ }
    };
    ws.onclose = () => {
      surStatut(false);
      if (ferme) return;
      essai += 1;
      minuteur = setTimeout(connecter, Math.min(5000, 400 * essai));
    };
    ws.onerror = () => ws?.close();
  };
  connecter();
  return () => { ferme = true; clearTimeout(minuteur); ws?.close(); };
}
