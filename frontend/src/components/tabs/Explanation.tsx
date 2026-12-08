import { AnimatePresence, motion } from "motion/react";
import {
  BookMarked, Bot, ChevronLeft, ChevronRight, CircleAlert, Footprints, Lightbulb, Pause, Play,
  RotateCcw, Sparkles,
} from "lucide-react";
import { useEffect, useState } from "react";
import type { Rapport, Trace } from "../../lib/types";
import { cx } from "../../lib/ui";
import { Card, CertitudeMeter, Rich, SectionTitle } from "../ui";

interface Props {
  r: Rapport;
  onFocus: (l: [number, number]) => void;
  onTrace: (line: number | null) => void;
}

export default function Explanation({ r, onFocus, onTrace }: Props) {
  const e = r.explication;
  return (
    <div className="space-y-4">
      <Card glow>
        <SectionTitle icon={<Sparkles className="size-4" />}>En une phrase</SectionTitle>
        <p className="text-[15.5px] leading-relaxed text-slate-100"><Rich text={e.resume} /></p>
        {e.intention && (
          <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
            <span className="text-slate-400">Intention probable :</span>
            <span className="font-medium text-cyan-100"><Rich text={e.intention} /></span>
            <CertitudeMeter value={e.confiance_intention} />
          </div>
        )}
      </Card>

      {(e.resume_modele || e.details_modele?.length) && (
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
          <Card className="border-violet-400/20">
            <SectionTitle icon={<Bot className="size-4 text-violet-300" />} aside={<span className="rounded-full bg-violet-500/15 px-2 py-0.5 text-[10.5px] text-violet-200">{r.moteur.modele}</span>}>
              Explication rédigée par le modèle
            </SectionTitle>
            {e.resume_modele && <p className="text-[14.5px] leading-relaxed text-slate-200"><Rich text={e.resume_modele} /></p>}
            {e.intention_modele && <p className="mt-2 text-sm text-violet-200/80">Intention selon le modèle : {e.intention_modele}</p>}
            {e.details_modele?.map((d, i) => (
              <div key={i} className="mt-3 rounded-xl bg-white/[0.03] p-3 text-sm text-slate-300">
                <div className="mb-1 font-medium text-slate-100">{d.titre}</div><Rich text={d.texte} />
              </div>
            ))}
          </Card>
        </motion.div>
      )}

      {e.traces.map((t) => <TracePlayer key={t.fonction} t={t} onTrace={onTrace} />)}

      {e.details.map((d, i) => (
        <motion.div key={d.titre + i} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.05 * i }}>
          <Card>
            <div className="mb-2 flex items-start justify-between gap-3">
              <button onClick={() => onFocus(d.lignes)} className="group text-left">
                <div className="text-[11px] uppercase tracking-[0.14em] text-slate-500">{d.type}</div>
                <div className="font-mono text-[15px] font-semibold text-white group-hover:text-cyan-200">{d.titre}</div>
              </button>
              <span className="shrink-0 rounded-md bg-white/5 px-2 py-0.5 font-mono text-[11px] text-slate-400">L{d.lignes[0]}–{d.lignes[1]}</span>
            </div>
            <p className="text-[14px] leading-relaxed text-slate-300"><Rich text={d.texte} /></p>
            {d.etapes.length > 0 && (
              <ol className="relative mt-4 space-y-0.5 border-l border-white/10 pl-0">
                {d.etapes.map((s, j) => (
                  <li key={j}>
                    <button onClick={() => onFocus([s.ligne, s.fin_ligne])}
                      className="group relative flex w-full items-start gap-3 rounded-lg py-1.5 pr-2 text-left hover:bg-white/[0.04]"
                      style={{ paddingLeft: 16 + s.profondeur * 22 }}>
                      <span className="absolute -left-[4.5px] top-3 size-2 rounded-full border border-ink-900 bg-violet-400/70 group-hover:bg-cyan-300" />
                      <span className="mt-0.5 w-7 shrink-0 font-mono text-[10.5px] text-slate-600">L{s.ligne}</span>
                      <span className="text-[13.5px] leading-snug text-slate-300"><Rich text={s.texte} /></span>
                    </button>
                  </li>
                ))}
              </ol>
            )}
          </Card>
        </motion.div>
      ))}

      {e.concepts.length > 0 && (
        <Card>
          <SectionTitle icon={<BookMarked className="size-4" />}>Notions utilisées</SectionTitle>
          <div className="grid gap-2 sm:grid-cols-2">
            {e.concepts.map((c) => (
              <div key={c.mot} className="rounded-xl border border-white/8 bg-white/[0.025] p-3">
                <code className="font-mono text-sm font-semibold text-violet-200">{c.mot}</code>
                <p className="mt-1 text-[12.5px] leading-snug text-slate-400">{c.definition}</p>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card>
        <SectionTitle icon={<Lightbulb className="size-4" />}>Points clés</SectionTitle>
        <ul className="space-y-1.5 text-[13.5px] text-slate-300">
          {e.points_cles.map((p, i) => <li key={i} className="flex gap-2"><span className="mt-2 size-1 shrink-0 rounded-full bg-cyan-300" />{p}</li>)}
        </ul>
      </Card>
    </div>
  );
}

function TracePlayer({ t, onTrace }: { t: Trace; onTrace: (line: number | null) => void }) {
  const [i, setI] = useState(0);
  const [playing, setPlaying] = useState(false);
  const step = t.etapes[i];
  const total = t.etapes.length;

  useEffect(() => {
    onTrace(step?.ligne ?? null);
  }, [step, onTrace]);
  useEffect(() => () => onTrace(null), [onTrace]);
  useEffect(() => {
    if (!playing) return;
    if (i >= total - 1) { setPlaying(false); return; }
    const id = setTimeout(() => setI((x) => x + 1), 850);
    return () => clearTimeout(id);
  }, [playing, i, total]);

  const prev = i > 0 ? t.etapes[i - 1].variables : {};
  const vars = Object.entries(step?.variables ?? {});

  return (
    <Card className="overflow-hidden border-emerald-300/15">
      <SectionTitle icon={<Footprints className="size-4 text-emerald-300" />}
        aside={<span className="font-mono text-[11px] text-slate-500">exécution simulée · sans exec()</span>}>
        Déroulé pas à pas — {t.fonction}()
      </SectionTitle>
      <div className="mb-3 rounded-xl bg-emerald-400/[0.06] px-3 py-2 text-[13.5px] leading-relaxed text-emerald-50/90">{t.resume}</div>
      <div className="grid gap-3 md:grid-cols-[1fr_1.1fr]">
        <div className="rounded-xl border border-white/8 bg-ink-950/60 p-3">
          <div className="mb-2 flex items-center justify-between text-[11px] text-slate-500">
            <span>Étape {Math.min(i + 1, total)} / {total}{t.tronque ? "+" : ""}</span>
            <span className="font-mono">ligne {step?.ligne}</span>
          </div>
          <AnimatePresence mode="wait">
            <motion.div key={i} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.18 }}>
              <pre className="overflow-x-auto rounded-lg bg-white/[0.04] px-3 py-2 font-mono text-[13px] text-cyan-100">{step?.code}</pre>
              {step?.note && <div className="mt-2 text-[12.5px] text-emerald-200">→ {step.note}</div>}
            </motion.div>
          </AnimatePresence>
          <div className="mt-3 h-1 overflow-hidden rounded-full bg-white/5">
            <motion.div className="h-full bg-gradient-to-r from-emerald-400 to-cyan-300" animate={{ width: `${((i + 1) / total) * 100}%` }} />
          </div>
          <div className="mt-3 flex items-center justify-center gap-1.5">
            <IconBtn onClick={() => { setI(0); setPlaying(false); }} label="Recommencer"><RotateCcw className="size-4" /></IconBtn>
            <IconBtn onClick={() => setI((x) => Math.max(0, x - 1))} label="Précédent"><ChevronLeft className="size-4" /></IconBtn>
            <button onClick={() => { if (i >= total - 1) setI(0); setPlaying((p) => !p); }}
              className="grid size-10 place-items-center rounded-full bg-gradient-to-br from-emerald-400 to-cyan-400 text-ink-900 shadow-[0_0_24px_-4px_rgba(52,211,153,0.7)] transition hover:scale-105"
              aria-label={playing ? "Pause" : "Lecture"}>
              {playing ? <Pause className="size-4" fill="currentColor" /> : <Play className="size-4 translate-x-px" fill="currentColor" />}
            </button>
            <IconBtn onClick={() => setI((x) => Math.min(total - 1, x + 1))} label="Suivant"><ChevronRight className="size-4" /></IconBtn>
          </div>
        </div>
        <div className="rounded-xl border border-white/8 bg-ink-950/60 p-3">
          <div className="mb-2 text-[11px] uppercase tracking-[0.14em] text-slate-500">Variables</div>
          <div className="space-y-1">
            {vars.map(([k, v]) => {
              const changed = prev[k] !== v;
              return (
                <motion.div key={k} layout className={cx("flex items-center justify-between gap-3 rounded-lg px-2.5 py-1.5 font-mono text-[12.5px]", changed ? "bg-emerald-400/10" : "bg-white/[0.02]")}>
                  <span className="text-violet-200">{k}</span>
                  <motion.span key={v} initial={{ opacity: 0.2, scale: 1.15 }} animate={{ opacity: 1, scale: 1 }} className={cx("truncate", changed ? "text-emerald-200" : "text-slate-300")}>{v}</motion.span>
                </motion.div>
              );
            })}
          </div>
          <div className="mt-3 border-t border-white/5 pt-2 text-[12.5px]">
            {t.erreur ? (
              <span className="text-rose-300">Arrêt sur {t.erreur}</span>
            ) : (
              <span className="text-slate-400">Résultat : <span className="font-mono text-emerald-200">{t.resultat}</span></span>
            )}
          </div>
        </div>
      </div>
      {t.cas_limite && (
        <div className={cx("mt-3 flex items-start gap-2 rounded-xl border px-3 py-2 text-[13px]", t.cas_limite.erreur ? "border-rose-400/25 bg-rose-500/[0.07] text-rose-100" : "border-white/10 bg-white/[0.03] text-slate-300")}>
          <CircleAlert className="mt-0.5 size-4 shrink-0" />
          <span>
            Cas limite testé : <code className="font-mono">{t.cas_limite.entree}</code> →{" "}
            {t.cas_limite.erreur ? <b className="font-mono">{t.cas_limite.erreur}</b> : <span className="font-mono">{t.cas_limite.resultat}</span>}
            {t.cas_limite.erreur && " — c'est exactement le problème potentiel signalé dans les constats."}
          </span>
        </div>
      )}
    </Card>
  );
}

function IconBtn({ children, onClick, label }: { children: React.ReactNode; onClick: () => void; label: string }) {
  return (
    <button onClick={onClick} aria-label={label} title={label}
      className="grid size-8 place-items-center rounded-full border border-white/10 bg-white/[0.04] text-slate-300 transition hover:bg-white/10">
      {children}
    </button>
  );
}
