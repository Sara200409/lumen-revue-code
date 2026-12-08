import { AnimatePresence, motion } from "motion/react";
import {
  BookOpenText, BrainCircuit, Check, FileCode2, FileText, FlaskConical, Minus, ScanSearch,
  ShieldCheck, X,
} from "lucide-react";
import { useEffect, useRef } from "react";
import type { PipelineStep } from "../lib/types";
import { cx } from "../lib/ui";

export const STEPS = [
  { id: "pretraitement", nom: "Prétraitement", icon: FileCode2, f: "F1·F2" },
  { id: "analyse_statique", nom: "Analyse statique", icon: ScanSearch, f: "F4" },
  { id: "prompt", nom: "Prompt & RAG", icon: BookOpenText, f: "F7" },
  { id: "modele", nom: "Modèle", icon: BrainCircuit, f: "F3–F8" },
  { id: "post_traitement", nom: "Vérification", icon: ShieldCheck, f: "F8" },
  { id: "execution", nom: "Tests isolés", icon: FlaskConical, f: "opt." },
  { id: "rapport", nom: "Rapport", icon: FileText, f: "F2–F8" },
];

export default function Pipeline({ steps, running }: { steps: Record<string, PipelineStep>; running: boolean }) {
  const doneCount = STEPS.filter((s) => steps[s.id] && steps[s.id].statut !== "en_cours").length;
  return (
    <div className="relative">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2 text-[12px] font-semibold uppercase tracking-[0.14em] text-slate-400">
          Pipeline d'analyse hybride
        </div>
        <div className="text-[11px] tabular-nums text-slate-500">{doneCount}/{STEPS.length} étapes</div>
      </div>
      <div className="relative grid grid-cols-7 gap-1.5">
        <div className="absolute left-[7%] right-[7%] top-[19px] h-px bg-white/8" />
        <motion.div
          className="absolute left-[7%] top-[19px] h-px bg-gradient-to-r from-violet-400 via-cyan-300 to-emerald-300"
          animate={{ width: `${(Math.max(doneCount - 1, 0) / (STEPS.length - 1)) * 86}%` }}
          transition={{ duration: 0.5, ease: "easeOut" }}
        />
        {STEPS.map((s, i) => {
          const st = steps[s.id]?.statut;
          const Icon = s.icon;
          const active = st === "en_cours";
          return (
            <div key={s.id} className="group relative flex flex-col items-center text-center" title={steps[s.id]?.resume || s.nom}>
              <motion.div
                initial={false}
                animate={{ scale: active ? 1.08 : 1 }}
                className={cx(
                  "relative z-10 grid size-10 place-items-center rounded-xl border transition-colors duration-300",
                  !st && "border-white/10 bg-ink-800 text-slate-500",
                  active && "border-cyan-300/60 bg-cyan-400/10 text-cyan-200 shadow-[0_0_24px_-2px_rgba(34,211,238,0.55)]",
                  st === "termine" && "border-emerald-300/40 bg-emerald-400/10 text-emerald-200",
                  st === "ignore" && "border-white/10 bg-ink-800 text-slate-600",
                  st === "erreur" && "border-rose-400/50 bg-rose-500/10 text-rose-300",
                )}
              >
                {active && <span className="absolute inset-0 animate-ping rounded-xl border border-cyan-300/40" />}
                <Icon className="size-[18px]" strokeWidth={1.8} />
                <AnimatePresence>
                  {st && st !== "en_cours" && (
                    <motion.span
                      initial={{ scale: 0 }} animate={{ scale: 1 }}
                      className={cx(
                        "absolute -right-1.5 -top-1.5 grid size-4 place-items-center rounded-full ring-2 ring-ink-900",
                        st === "termine" && "bg-emerald-400 text-ink-900",
                        st === "ignore" && "bg-slate-600 text-ink-900",
                        st === "erreur" && "bg-rose-400 text-ink-900",
                      )}
                    >
                      {st === "termine" ? <Check className="size-2.5" strokeWidth={4} /> : st === "erreur" ? <X className="size-2.5" strokeWidth={4} /> : <Minus className="size-2.5" strokeWidth={4} />}
                    </motion.span>
                  )}
                </AnimatePresence>
              </motion.div>
              <div className={cx("mt-2 text-[11px] font-medium leading-tight", st ? "text-slate-200" : "text-slate-500", active && "shimmer-text")}>
                {s.nom}
              </div>
              <div className="mt-0.5 font-mono text-[9.5px] text-slate-600">
                {steps[s.id]?.duree_ms != null && st !== "en_cours" ? `${steps[s.id]!.duree_ms} ms` : s.f}
              </div>
              {steps[s.id]?.resume && (
                <div className="pointer-events-none absolute top-[74px] z-30 hidden w-48 rounded-lg border border-white/10 bg-ink-800/95 p-2 text-left text-[11px] text-slate-300 shadow-xl group-hover:block"
                  style={{ left: i > 4 ? "auto" : i < 2 ? 0 : "50%", right: i > 4 ? 0 : "auto", transform: i >= 2 && i <= 4 ? "translateX(-50%)" : undefined }}>
                  {steps[s.id]!.resume}
                </div>
              )}
            </div>
          );
        })}
      </div>
      {running && doneCount === 0 && (
        <div className="mt-3 text-center text-[11px] text-slate-500">Initialisation…</div>
      )}
    </div>
  );
}

export function LiveTokens({ text, n, model, ms }: { text: string; n: number; model: string; ms: number }) {
  const ref = useRef<HTMLPreElement>(null);
  useEffect(() => {
    if (ref.current) ref.current.scrollTop = ref.current.scrollHeight;
  }, [text]);
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 8 }}
      className="relative overflow-hidden rounded-xl border border-violet-400/25 bg-ink-950/80">
      <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-violet-400 to-transparent" />
      <div className="flex items-center justify-between border-b border-white/5 px-3 py-2">
        <div className="flex items-center gap-2 text-[11.5px] text-violet-200">
          <span className="relative flex size-2">
            <span className="absolute inline-flex size-full animate-ping rounded-full bg-violet-400 opacity-75" />
            <span className="relative inline-flex size-2 rounded-full bg-violet-400" />
          </span>
          <BrainCircuit className="size-3.5" /> {model} rédige l'analyse en direct
        </div>
        <div className="font-mono text-[10.5px] tabular-nums text-slate-500">
          {n} fragments · {(ms / 1000).toFixed(1)} s · {(n / Math.max(ms / 1000, 0.1)).toFixed(1)} /s
        </div>
      </div>
      <pre ref={ref} className="max-h-28 overflow-auto whitespace-pre-wrap break-all px-3 py-2 font-mono text-[11px] leading-relaxed text-slate-400">
        {text || "Lecture du prompt (contexte, constats, règles)…"}
        <span className="ml-0.5 inline-block h-3 w-1.5 translate-y-0.5 animate-pulse bg-violet-300" />
      </pre>
    </motion.div>
  );
}
