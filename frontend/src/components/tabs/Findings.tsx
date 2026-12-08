import { AnimatePresence, motion } from "motion/react";
import { Info, ListFilter } from "lucide-react";
import { useMemo, useState } from "react";
import type { Constat, Rapport, TypeConstat } from "../../lib/types";
import { SEV_LABEL, SOURCE_LABEL, TYPE_META, cx } from "../../lib/ui";
import { CertitudeMeter, TypeBadge } from "../ui";

const FILTERS: { id: "tous" | TypeConstat; label: string }[] = [
  { id: "tous", label: "Tous" },
  { id: "erreur", label: "Erreurs" },
  { id: "mauvaise_pratique", label: "Pratiques" },
  { id: "probleme_potentiel", label: "Potentiels" },
  { id: "hors_portee", label: "Hors portée" },
];

export default function Findings({ r, onFocus, focused }: { r: Rapport; onFocus: (l: [number, number]) => void; focused: [number, number] | null }) {
  const [filter, setFilter] = useState<"tous" | TypeConstat>("tous");
  const [onlyCertain, setOnlyCertain] = useState(false);
  const list = useMemo(
    () => r.constats.filter((c) => (filter === "tous" || c.type === filter) && (!onlyCertain || c.certitude === "elevee")),
    [r.constats, filter, onlyCertain],
  );
  const count = (t: "tous" | TypeConstat) => (t === "tous" ? r.constats.length : r.constats.filter((c) => c.type === t).length);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <ListFilter className="size-4 text-slate-500" />
        {FILTERS.map((f) => (
          <button key={f.id} onClick={() => setFilter(f.id)}
            className={cx("rounded-full border px-3 py-1 text-[12px] transition",
              filter === f.id ? "border-violet-300/40 bg-violet-400/15 text-white" : "border-white/10 bg-white/[0.03] text-slate-400 hover:text-slate-200")}>
            {f.label} <span className="ml-1 tabular-nums text-slate-500">{count(f.id)}</span>
          </button>
        ))}
        <label className="ml-auto flex cursor-pointer items-center gap-2 text-[12px] text-slate-400">
          <input type="checkbox" checked={onlyCertain} onChange={(e) => setOnlyCertain(e.target.checked)} className="accent-violet-400" />
          Seulement les constats certains
        </label>
      </div>

      <div className="space-y-2">
        <AnimatePresence initial={false}>
          {list.map((c, i) => <Row key={c.id} c={c} i={i} onFocus={onFocus} active={!!focused && focused[0] === c.ligne} />)}
        </AnimatePresence>
        {list.length === 0 && (
          <div className="rounded-2xl border border-dashed border-white/10 p-8 text-center text-sm text-slate-500">Aucun constat pour ce filtre.</div>
        )}
      </div>

      <div className="flex gap-2 rounded-2xl border border-amber-300/15 bg-amber-300/[0.05] p-4 text-[12.5px] leading-relaxed text-amber-50/80">
        <Info className="mt-0.5 size-4 shrink-0 text-amber-300" />
        <div>
          <b className="text-amber-100">Une absence de remarque n'est pas une preuve de correction.</b> Les erreurs de syntaxe et les règles
          vérifiées par les outils sont certaines ; les problèmes logiques potentiels dépendent de votre intention et restent à confirmer.
          L'exécution du programme et les tests restent indispensables.
        </div>
      </div>
    </div>
  );
}

function Row({ c, i, onFocus, active }: { c: Constat; i: number; onFocus: (l: [number, number]) => void; active: boolean }) {
  return (
    <motion.button
      layout initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, scale: 0.98 }}
      transition={{ delay: Math.min(i * 0.025, 0.3) }}
      onClick={() => onFocus([c.ligne, c.fin_ligne])}
      className={cx("group relative w-full overflow-hidden rounded-2xl border p-4 text-left transition",
        active ? "border-cyan-300/40 bg-cyan-400/[0.06]" : "border-white/8 bg-white/[0.025] hover:border-white/15 hover:bg-white/[0.045]")}
    >
      <span className="absolute inset-y-0 left-0 w-[3px]" style={{ background: TYPE_META[c.type].ring }} />
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-[11px] text-slate-500">L{c.ligne}{c.fin_ligne !== c.ligne ? `–${c.fin_ligne}` : ""}</span>
        <TypeBadge type={c.type} compact />
        <span className="text-[14px] font-medium text-slate-100">{c.titre}</span>
        <span className="ml-auto flex items-center gap-3">
          <CertitudeMeter value={c.certitude} />
        </span>
      </div>
      <p className="mt-1.5 text-[13.5px] leading-relaxed text-slate-400">{c.description}</p>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-[10.5px] text-slate-500">
        <span className="rounded bg-white/5 px-1.5 py-0.5 font-mono">{c.code}</span>
        <span className={cx("rounded px-1.5 py-0.5", c.source === "llm" ? "bg-violet-500/15 text-violet-200" : "bg-white/5")}>{SOURCE_LABEL[c.source] ?? c.source}</span>
        <span>{SEV_LABEL[c.severite]}</span>
        <span>· critère {c.critere}</span>
      </div>
    </motion.button>
  );
}
