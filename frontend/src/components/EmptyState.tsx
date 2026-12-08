import { motion } from "motion/react";
import {
  ArrowRight, BookOpenCheck, BrainCircuit, Bug, FileCode2, Gauge, Lightbulb, ScrollText, Wand2,
} from "lucide-react";
import type { Exemple } from "../lib/types";

const FEATURES = [
  { f: "F2", icon: FileCode2, t: "Analyse structurée", d: "Fonctions, boucles, intention probable" },
  { f: "F3", icon: ScrollText, t: "Explication", d: "Pas à pas, adaptée à votre niveau" },
  { f: "F4", icon: Bug, t: "Détection", d: "Certain ou hypothèse : toujours précisé" },
  { f: "F5", icon: Gauge, t: "Évaluation", d: "6 critères, score et radar" },
  { f: "F6", icon: Lightbulb, t: "Recommandations", d: "Hiérarchisées et actionnables" },
  { f: "F7", icon: BookOpenCheck, t: "Justifications", d: "Raison, bénéfice, référence PEP" },
  { f: "F8", icon: Wand2, t: "Version améliorée", d: "Diff vérifié, comportement signalé" },
  { f: "LLM", icon: BrainCircuit, t: "IA hybride", d: "Qwen2.5-Coder + analyse statique" },
];

export default function EmptyState({ examples, onPick, onRun }: { examples: Exemple[]; onPick: (e: Exemple) => void; onRun: () => void }) {
  return (
    <div className="relative flex min-h-full flex-col justify-center px-2 py-8">
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}>
        <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-violet-300/20 bg-violet-400/10 px-3 py-1 text-[12px] text-violet-100">
          <span className="size-1.5 animate-pulse rounded-full bg-violet-300" /> Assistant de revue de code · IA générative textuelle
        </div>
        <h1 className="text-4xl font-semibold leading-[1.08] tracking-tight text-white md:text-5xl">
          Votre code Python,<br />
          <span className="text-gradient">relu, expliqué et amélioré.</span>
        </h1>
        <p className="mt-4 max-w-xl text-[15px] leading-relaxed text-slate-400">
          Collez un programme à gauche, choisissez votre niveau, puis lancez l'analyse.
          Les erreurs certaines viennent des outils ; les hypothèses du modèle sont signalées comme telles.
          Chaque suggestion est justifiée.
        </p>
        <div className="mt-6 flex flex-wrap items-center gap-3">
          <button onClick={onRun}
            className="group relative inline-flex items-center gap-2 overflow-hidden rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-ink-900 shadow-[0_0_40px_-8px_rgba(167,139,250,0.8)] transition hover:scale-[1.02]">
            Analyser l'exemple fil rouge
            <ArrowRight className="size-4 transition group-hover:translate-x-0.5" />
          </button>
          <span className="text-[12px] text-slate-500">ou <kbd className="rounded border border-white/15 bg-white/5 px-1.5 py-0.5 font-mono text-[11px]">Ctrl</kbd> + <kbd className="rounded border border-white/15 bg-white/5 px-1.5 py-0.5 font-mono text-[11px]">Entrée</kbd> dans l'éditeur</span>
        </div>
      </motion.div>

      <div className="mt-10 grid grid-cols-2 gap-2.5 lg:grid-cols-4">
        {FEATURES.map((x, i) => (
          <motion.div key={x.f} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.15 + i * 0.05 }}
            className="group rounded-2xl glass p-3.5 transition hover:-translate-y-0.5 hover:border-white/15">
            <div className="mb-2 flex items-center justify-between">
              <x.icon className="size-[18px] text-violet-300 transition group-hover:text-cyan-300" strokeWidth={1.7} />
              <span className="font-mono text-[10px] text-slate-600">{x.f}</span>
            </div>
            <div className="text-[13px] font-medium text-slate-100">{x.t}</div>
            <div className="mt-0.5 text-[11.5px] leading-snug text-slate-500">{x.d}</div>
          </motion.div>
        ))}
      </div>

      {examples.length > 0 && (
        <div className="mt-8">
          <div className="mb-2 text-[11px] uppercase tracking-[0.16em] text-slate-500">Exemples prêts à analyser</div>
          <div className="flex flex-wrap gap-2">
            {examples.map((e) => (
              <button key={e.id} onClick={() => onPick(e)} title={e.description}
                className="rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5 text-[12.5px] text-slate-300 transition hover:border-violet-300/40 hover:bg-violet-400/10 hover:text-white">
                {e.titre}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
