import type { Certitude, Priorite, Severite, TypeConstat } from "./types";

export const TYPE_META: Record<TypeConstat, { label: string; short: string; color: string; dot: string; ring: string }> = {
  erreur: {
    label: "Erreur avérée",
    short: "Erreur",
    color: "text-rose-300 bg-rose-500/10 border-rose-400/25",
    dot: "bg-rose-400",
    ring: "#fb7185",
  },
  mauvaise_pratique: {
    label: "Mauvaise pratique",
    short: "Pratique",
    color: "text-amber-200 bg-amber-400/10 border-amber-300/25",
    dot: "bg-amber-300",
    ring: "#fbbf24",
  },
  probleme_potentiel: {
    label: "Problème potentiel — à confirmer",
    short: "Potentiel",
    color: "text-violet-200 bg-violet-500/10 border-violet-400/25",
    dot: "bg-violet-400",
    ring: "#a78bfa",
  },
  hors_portee: {
    label: "Hors du code fourni",
    short: "Hors portée",
    color: "text-slate-300 bg-slate-400/10 border-slate-300/20",
    dot: "bg-slate-400",
    ring: "#94a3b8",
  },
};

export const CERT_META: Record<Certitude, { label: string; bars: number; color: string }> = {
  elevee: { label: "Certitude élevée", bars: 3, color: "bg-emerald-400" },
  moyenne: { label: "Certitude moyenne", bars: 2, color: "bg-amber-300" },
  faible: { label: "Certitude faible", bars: 1, color: "bg-slate-400" },
};

export const PRIO_META: Record<Priorite, { label: string; color: string; glow: string }> = {
  elevee: { label: "Priorité élevée", color: "text-rose-200 bg-rose-500/15 border-rose-400/30", glow: "from-rose-500/30" },
  moyenne: { label: "Priorité moyenne", color: "text-amber-100 bg-amber-400/15 border-amber-300/30", glow: "from-amber-400/25" },
  faible: { label: "Priorité faible", color: "text-sky-100 bg-sky-400/10 border-sky-300/25", glow: "from-sky-400/20" },
};

export const SEV_LABEL: Record<Severite, string> = {
  critique: "Critique",
  majeure: "Majeure",
  mineure: "Mineure",
  info: "Info",
};

export const SOURCE_LABEL: Record<string, string> = {
  analyse_statique: "Analyse AST",
  analyseur_syntaxique: "Analyseur syntaxique",
  ruff: "Ruff",
  llm: "Qwen · LLM",
};

export const NIVEAUX = [
  { id: "debutant", label: "Débutant", hint: "Pas à pas, très pédagogique" },
  { id: "etudiant", label: "Étudiant", hint: "Détaillé, relié aux principes" },
  { id: "confirme", label: "Confirmé", hint: "Synthétique, points saillants" },
  { id: "enseignant", label: "Enseignant", hint: "Structuré, réutilisable" },
] as const;

export function scoreColor(score: number): string {
  if (score >= 85) return "#34d399";
  if (score >= 70) return "#22d3ee";
  if (score >= 55) return "#fbbf24";
  if (score >= 40) return "#fb923c";
  return "#fb7185";
}

export function noteColor(note: number): string {
  return scoreColor(note * 10);
}

export function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(" ");
}
