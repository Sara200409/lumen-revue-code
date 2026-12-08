import type { Rapport } from "./types";
import { TYPE_META } from "./ui";

const PRIO = { elevee: "Élevée", moyenne: "Moyenne", faible: "Faible" } as const;

export function toMarkdown(r: Rapport): string {
  const ev = r.evaluation;
  const L: string[] = [];
  L.push(`# Rapport de revue de code Python`);
  L.push(`_${new Date(r.cree_le).toLocaleString("fr-FR")} · niveau ${r.niveau} · ${r.moteur.nom} (${r.moteur.modele})_`, "");
  L.push(`## Synthèse`, "", `**Score : ${ev.score_global}/100 (${ev.grade})**${r.apres ? ` → ${r.apres.score_global}/100 après amélioration` : ""}`, "", ev.synthese, "");
  L.push(`## Explication`, "", r.explication.resume.replace(/`/g, "`"), "");
  if (r.explication.resume_modele) L.push(`> ${r.explication.resume_modele}`, "");
  for (const d of r.explication.details) {
    L.push(`### ${d.titre} (lignes ${d.lignes[0]}–${d.lignes[1]})`, "", d.texte, "");
    for (const s of d.etapes) L.push(`${"  ".repeat(s.profondeur)}- L${s.ligne} : ${s.texte}`);
    if (d.etapes.length) L.push("");
  }
  for (const t of r.explication.traces) L.push(`**Déroulé** : ${t.resume}`, "");
  L.push(`## Évaluation`, "", `| Critère | Note | Appréciation | Commentaire |`, `|---|---|---|---|`);
  for (const c of Object.values(ev.criteres)) L.push(`| ${c.nom} | ${c.note}/10 | ${c.appreciation} | ${c.commentaire} |`);
  L.push("", `_${ev.avertissement}_`, "");
  L.push(`## Constats (${r.constats.length})`, "");
  for (const c of r.constats) {
    L.push(`- **L${c.ligne} · ${TYPE_META[c.type].label}** — ${c.titre} : ${c.description} _(certitude ${c.certitude}, ${c.code})_`);
  }
  L.push("", `## Recommandations`, "");
  for (const x of r.recommandations) {
    L.push(`### ${x.id} · ${x.action} — priorité ${PRIO[x.priorite].toLowerCase()}${x.appliquee ? " ✅" : ""}`);
    L.push(`- **Constat** : ${x.justification.constat}`, `- **Raison** : ${x.justification.raison}`);
    if (x.justification.benefice) L.push(`- **Bénéfice** : ${x.justification.benefice}`);
    if (x.justification.reference) L.push(`- **Référence** : ${x.justification.reference.source} — ${x.justification.reference.titre}${x.justification.reference.url ? ` (${x.justification.reference.url})` : ""}`);
    L.push(`- **Confiance** : ${x.justification.confiance}`, "");
  }
  if (r.code_ameliore) {
    L.push(`## Version améliorée`, "", "```python", r.code_ameliore.trimEnd(), "```", "");
    L.push(`### Changements`, ...r.changements.map((c) => `- ${c.description}`), "");
    if (r.changements_de_comportement.length) {
      L.push(`### ⚠️ Changements de comportement`, ...r.changements_de_comportement.map((c) => `- ${c}`), "");
    }
  }
  L.push(`## Limites`, ...r.limites.map((l) => `- ${l}`), "");
  L.push(`## Code analysé`, "", "```python", r.code.trimEnd(), "```");
  return L.join("\n");
}

export function download(name: string, content: string, type = "text/markdown") {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([content], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export interface HistoryItem {
  id: string;
  date: string;
  titre: string;
  score: number;
  grade: string;
  code: string;
  tests: string;
  niveau: string;
}

const KEY = "lumen.historique.v1";

export function loadHistory(): HistoryItem[] {
  try {
    return JSON.parse(localStorage.getItem(KEY) || "[]");
  } catch {
    return [];
  }
}

export function pushHistory(item: HistoryItem): HistoryItem[] {
  const list = [item, ...loadHistory().filter((h) => h.code !== item.code)].slice(0, 12);
  localStorage.setItem(KEY, JSON.stringify(list));
  return list;
}
