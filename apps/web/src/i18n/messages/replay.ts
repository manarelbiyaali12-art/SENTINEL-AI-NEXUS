import type { Catalog } from "../index";

const catalog: Catalog = {
  fr: {
    "replay.intro": "Choisissez une séquence à rejouer.",
    "replay.verdict.detected": "Fraude détectée", "replay.verdict.false": "Fausse alerte", "replay.verdict.missed": "Fraude manquée", "replay.verdict.none": "Rien à signaler",
    "replay.current": "{amount} à {time}", "replay.examine": "Examiner",
    "replay.strip.aria": "Séquence, position {position} sur {total}", "replay.threshold": "seuil {threshold}",
    "replay.position": "Position", "replay.sequence": "Séquence", "replay.sequence.n": "Séquence {n}",
    "replay.event": "Événement", "replay.pause": "Pause", "replay.play": "Lecture",
    "replay.legend": "Rouge · Alerte   /   Ambre · Fraude manquée",
    "replay.fig.replayed": "rejouées", "replay.fig.alerts": "alertes", "replay.fig.detected": "fraudes détectées", "replay.fig.exposure": "montant en alerte",
  },
  en: {
    "replay.intro": "Choose a sequence to replay.",
    "replay.verdict.detected": "Fraud detected", "replay.verdict.false": "False alarm", "replay.verdict.missed": "Fraud missed", "replay.verdict.none": "Nothing to report",
    "replay.current": "{amount} at {time}", "replay.examine": "Examine",
    "replay.strip.aria": "Sequence, position {position} of {total}", "replay.threshold": "threshold {threshold}",
    "replay.position": "Position", "replay.sequence": "Sequence", "replay.sequence.n": "Sequence {n}",
    "replay.event": "Event", "replay.pause": "Pause", "replay.play": "Play",
    "replay.legend": "Red · Alert   /   Amber · Missed fraud",
    "replay.fig.replayed": "replayed", "replay.fig.alerts": "alerts", "replay.fig.detected": "frauds detected", "replay.fig.exposure": "amount in alert",
  },
  es: {
    "replay.intro": "Elija una secuencia para reproducir.",
    "replay.verdict.detected": "Fraude detectado", "replay.verdict.false": "Falsa alarma", "replay.verdict.missed": "Fraude no detectado", "replay.verdict.none": "Nada que señalar",
    "replay.current": "{amount} a {time}", "replay.examine": "Examinar",
    "replay.strip.aria": "Secuencia, posición {position} de {total}", "replay.threshold": "umbral {threshold}",
    "replay.position": "Posición", "replay.sequence": "Secuencia", "replay.sequence.n": "Secuencia {n}",
    "replay.event": "Evento", "replay.pause": "Pausa", "replay.play": "Reproducir",
    "replay.legend": "Rojo · Alerta   /   Ámbar · Fraude no detectado",
    "replay.fig.replayed": "reproducidas", "replay.fig.alerts": "alertas", "replay.fig.detected": "fraudes detectados", "replay.fig.exposure": "importe en alerta",
  },
};
export default catalog;
