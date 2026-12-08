import { AnimatePresence, motion } from "motion/react";
import { BadgeCheck, Bot, ChevronDown, ExternalLink, Scale, Target, TrendingUp, Wand2 } from "lucide-react";
import { useState } from "react";
import type { Rapport, Recommandation } from "../../lib/types";
import { PRIO_META, cx } from "../../lib/ui";
import { CertitudeMeter, TypeBadge } from "../ui";

export default function Recommendations({ r, onFocus, onShowFix }: { r: Rapport; onFocus: (l: [number, number]) => void; onShowFix: () => void }) {
  const groups = (["elevee", "moyenne", "faible"] as const).map((p) => ({ p, items: r.recommandations.filter((x) => x.priorite === p) }));
  const applied = r.recommandations.filter((x) => x.appliquee).length;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl glass px-4 py-3">
        <div className="text-[13.5px] text-slate-300">
          <b className="text-white">{r.recommandations.length}</b> recommandation(s) hiérarchisée(s), chacune justifiée.
          {applied > 0 && <> <b className="text-emerald-300">{applied}</b> déjà intégrée(s) dans la version améliorée.</>}
        </div>
        {r.code_ameliore && (
          <button onClick={onShowFix} className="flex items-center gap-1.5 rounded-full bg-emerald-400/15 px-3 py-1.5 text-[12px] text-emerald-100 hover:bg-emerald-400/25">
            <Wand2 className="size-3.5" /> Voir la version améliorée
          </button>
        )}
      </div>
      {groups.filter((g) => g.items.length).map((g) => (
        <section key={g.p}>
          <div className="mb-2 flex items-center gap-2">
            <span className={cx("rounded-full border px-2.5 py-0.5 text-[11px] font-semibold", PRIO_META[g.p].color)}>{PRIO_META[g.p].label}</span>
            <span className="h-px flex-1 bg-white/5" />
          </div>
          <div className="space-y-2.5">
            {g.items.map((rec, i) => <RecCard key={rec.id} rec={rec} i={i} onFocus={onFocus} defaultOpen={g.p === "elevee" && i === 0} />)}
          </div>
        </section>
      ))}
      {r.recommandations.length === 0 && (
        <div className="rounded-2xl border border-dashed border-white/10 p-10 text-center text-slate-400">Aucune recommandation : le code respecte les critères vérifiés.</div>
      )}
    </div>
  );
}

function RecCard({ rec, i, onFocus, defaultOpen }: { rec: Recommandation; i: number; onFocus: (l: [number, number]) => void; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(!!defaultOpen);
  const j = rec.justification;
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}
      className={cx("relative overflow-hidden rounded-2xl border border-white/8 bg-white/[0.025] transition", open && "border-white/15 bg-white/[0.04]")}>
      <div className={cx("pointer-events-none absolute -left-10 -top-10 size-32 rounded-full bg-gradient-to-br to-transparent blur-2xl", PRIO_META[rec.priorite].glow)} />
      <button onClick={() => setOpen((o) => !o)} className="relative flex w-full items-start gap-3 p-4 text-left">
        <span className="mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg bg-white/[0.06] font-mono text-[11px] text-slate-300">{rec.id}</span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[14.5px] font-medium text-white">{rec.action}</span>
            {rec.appliquee && (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-400/15 px-2 py-0.5 text-[10.5px] text-emerald-200">
                <BadgeCheck className="size-3" /> appliquée
              </span>
            )}
            {rec.source === "llm" && (
              <span className="inline-flex items-center gap-1 rounded-full bg-violet-500/15 px-2 py-0.5 text-[10.5px] text-violet-200"><Bot className="size-3" /> modèle</span>
            )}
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
            <span onClick={(e) => { e.stopPropagation(); onFocus([rec.lignes[0], rec.lignes[rec.lignes.length - 1]]); }} className="cursor-pointer font-mono hover:text-cyan-300">
              ligne{rec.lignes.length > 1 ? "s" : ""} {rec.lignes.join(", ")}
            </span>
            <TypeBadge type={rec.type_constat} compact />
            <CertitudeMeter value={j.confiance} withLabel={false} />
            <span>confiance {j.confiance === "elevee" ? "élevée" : j.confiance}</span>
          </div>
        </div>
        <ChevronDown className={cx("mt-1 size-4 shrink-0 text-slate-500 transition", open && "rotate-180")} />
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.25 }} className="relative overflow-hidden">
            <div className="grid gap-2 px-4 pb-4 sm:grid-cols-2">
              <Block icon={<Target className="size-3.5" />} title="Constat" text={j.constat} />
              <Block icon={<Scale className="size-3.5" />} title="Pourquoi" text={j.raison} />
              <Block icon={<TrendingUp className="size-3.5" />} title="Bénéfice attendu" text={j.benefice} />
              {j.reference ? (
                <div className="rounded-xl border border-cyan-300/15 bg-cyan-400/[0.04] p-3">
                  <div className="mb-1 flex items-center justify-between gap-2 text-[11px] uppercase tracking-[0.12em] text-cyan-200/80">
                    Référence · {j.reference.source}
                    {j.reference.url && (
                      <a href={j.reference.url} target="_blank" rel="noreferrer" className="flex items-center gap-1 normal-case tracking-normal text-cyan-300 hover:underline">
                        source <ExternalLink className="size-3" />
                      </a>
                    )}
                  </div>
                  <div className="text-[13px] font-medium text-slate-100">{j.reference.titre}</div>
                  {j.reference.extrait && <p className="mt-1 text-[12px] leading-snug text-slate-400">{j.reference.extrait}</p>}
                </div>
              ) : (
                <Block title="Référence" text="Bon sens et lisibilité (pas de convention formelle)." />
              )}
            </div>
            {rec.avant && (
              <div className="px-4 pb-4">
                <div className="mb-1 text-[11px] uppercase tracking-[0.12em] text-slate-500">Code concerné</div>
                <pre className="overflow-x-auto rounded-xl border border-white/8 bg-ink-950/70 p-3 font-mono text-[12.5px] text-rose-100/90">{rec.avant}</pre>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

function Block({ title, text, icon }: { title: string; text: string; icon?: React.ReactNode }) {
  if (!text) return null;
  return (
    <div className="rounded-xl border border-white/8 bg-white/[0.025] p-3">
      <div className="mb-1 flex items-center gap-1.5 text-[11px] uppercase tracking-[0.12em] text-slate-500">{icon}{title}</div>
      <p className="text-[13px] leading-relaxed text-slate-300">{text}</p>
    </div>
  );
}
