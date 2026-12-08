import { motion } from "motion/react";
import { AlertTriangle, ArrowRight, Bot, Compass, Gauge, Layers, Sparkles, TriangleAlert } from "lucide-react";
import type { Rapport } from "../../lib/types";
import { TYPE_META, cx, noteColor, scoreColor } from "../../lib/ui";
import { Card, CertitudeMeter, CountUp, Radar, Rich, ScoreGauge, SectionTitle } from "../ui";

const ORDER = ["lisibilite", "organisation", "simplicite", "maintenabilite", "fiabilite", "conventions"];

export default function Overview({ r, onFocus }: { r: Rapport; onFocus: (l: [number, number]) => void }) {
  const ev = r.evaluation;
  const crit = ORDER.map((k) => ({ key: k, ...ev.criteres[k] }));
  const after = r.apres;
  const counts = r.compte_constats;
  const intention = r.explication.intention_modele || r.explication.intention;
  return (
    <div className="space-y-4">
      {!r.syntaxe_valide && r.erreur_syntaxe && (
        <motion.button
          initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }}
          onClick={() => onFocus([r.erreur_syntaxe!.ligne, r.erreur_syntaxe!.ligne])}
          className="flex w-full items-start gap-3 rounded-2xl border border-rose-400/30 bg-rose-500/10 p-4 text-left">
          <TriangleAlert className="mt-0.5 size-5 shrink-0 text-rose-300" />
          <div>
            <div className="font-semibold text-rose-100">Erreur de syntaxe ligne {r.erreur_syntaxe.ligne} — certaine</div>
            <div className="mt-1 text-sm text-rose-100/80">{r.erreur_syntaxe.explication}</div>
            <div className="mt-1 font-mono text-xs text-rose-200/60">Python : {r.erreur_syntaxe.message}</div>
          </div>
        </motion.button>
      )}

      <div className="grid gap-4 xl:grid-cols-[auto_1fr]">
        <Card glow className="flex flex-col items-center justify-center gap-4 px-7">
          <ScoreGauge score={ev.score_global} grade={ev.grade} />
          {after && (
            <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 1 }}
              className="flex items-center gap-2 rounded-full border border-emerald-300/25 bg-emerald-400/10 px-3 py-1 text-xs text-emerald-100">
              <Sparkles className="size-3.5" />
              Après amélioration
              <span className="font-semibold tabular-nums" style={{ color: scoreColor(ev.score_global) }}>{ev.score_global}</span>
              <ArrowRight className="size-3" />
              <span className="font-semibold tabular-nums" style={{ color: scoreColor(after.score_global) }}>{after.score_global}</span>
              <span className="text-emerald-300/70">(+{Math.max(after.score_global - ev.score_global, 0)})</span>
            </motion.div>
          )}
        </Card>

        <Card className="grid items-center gap-2 sm:grid-cols-[auto_1fr]">
          <div className="mx-auto">
            <Radar
              data={crit.map((c) => ({ label: c.nom, value: c.note }))}
              after={after ? ORDER.map((k) => after.criteres[k] ?? 0) : null}
            />
          </div>
          <div className="space-y-3">
            <div className="grid grid-cols-3 gap-2">
              {(["erreur", "mauvaise_pratique", "probleme_potentiel"] as const).map((t) => (
                <div key={t} className="rounded-xl border border-white/8 bg-white/[0.025] p-3">
                  <div className={cx("mb-1 size-1.5 rounded-full", TYPE_META[t].dot)} />
                  <CountUp value={counts[t] ?? 0} className="text-2xl font-semibold tabular-nums text-white" />
                  <div className="text-[11px] leading-tight text-slate-400">{TYPE_META[t].short === "Pratique" ? "Mauvaises pratiques" : TYPE_META[t].short === "Erreur" ? "Erreurs avérées" : "Problèmes potentiels"}</div>
                </div>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-[12px]">
              <Metric label="Lignes de code" value={r.metriques.lignes_code} />
              <Metric label="Fonctions / classes" value={`${r.metriques.nb_fonctions} / ${r.metriques.nb_classes}`} />
              <Metric label="Complexité max" value={r.metriques.complexite_max} />
              <Metric label="Indice maintenabilité" value={r.metriques.indice_maintenabilite} />
            </div>
            {after && (
              <div className="flex items-center gap-2 text-[11px] text-slate-500">
                <span className="inline-block h-0 w-5 border-t border-dashed border-emerald-300" /> version améliorée
                <span className="ml-2 inline-block h-0.5 w-5 rounded bg-violet-400" /> version actuelle
              </div>
            )}
          </div>
        </Card>
      </div>

      <Card>
        <SectionTitle icon={<Compass className="size-4" />}>Synthèse</SectionTitle>
        <p className="text-[15px] leading-relaxed text-slate-200">{ev.synthese}</p>
        {intention && (
          <div className="mt-3 flex flex-wrap items-center gap-2 rounded-xl border border-cyan-300/15 bg-cyan-400/[0.05] px-3 py-2 text-sm">
            <span className="text-cyan-200/80">Intention probable :</span>
            <span className="text-slate-100"><Rich text={intention} /></span>
            <span className="ml-auto"><CertitudeMeter value={r.explication.confiance_intention} /></span>
          </div>
        )}
      </Card>

      <Card>
        <SectionTitle icon={<Gauge className="size-4" />} aside={<span className="text-[11px] text-slate-500">Appréciation indicative, non normalisée</span>}>
          Évaluation par critère
        </SectionTitle>
        <div className="divide-y divide-white/5">
          {crit.map((c, i) => (
            <motion.div key={c.key} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.05 * i }}
              className="grid grid-cols-[120px_1fr_auto] items-center gap-4 py-2.5">
              <div className="text-sm font-medium text-slate-200">{c.nom}</div>
              <div>
                <div className="h-1.5 overflow-hidden rounded-full bg-white/5">
                  <motion.div className="h-full rounded-full" style={{ background: `linear-gradient(90deg, #8b5cf6, ${noteColor(c.note)})` }}
                    initial={{ width: 0 }} animate={{ width: `${c.note * 10}%` }} transition={{ duration: 0.9, delay: 0.1 + 0.05 * i, ease: "easeOut" }} />
                </div>
                <div className="mt-1.5 text-[12.5px] leading-snug text-slate-400">{c.commentaire}</div>
                {c.commentaire_modele && (
                  <div className="mt-1 flex gap-1.5 text-[12.5px] leading-snug text-violet-200/80"><Bot className="mt-0.5 size-3.5 shrink-0" />{c.commentaire_modele}</div>
                )}
              </div>
              <div className="text-right">
                <div className="text-lg font-semibold tabular-nums" style={{ color: noteColor(c.note) }}>{c.note.toFixed(1).replace(".0", "")}<span className="text-xs text-slate-500">/10</span></div>
                <div className="text-[11px] text-slate-500">{c.appreciation}</div>
              </div>
            </motion.div>
          ))}
        </div>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <SectionTitle icon={<Layers className="size-4" />}>Structure reconnue</SectionTitle>
          <div className="space-y-1.5">
            {(r.structure.fonctions ?? []).slice(0, 8).map((f) => (
              <button key={f.qualifie + f.ligne} onClick={() => onFocus([f.ligne, f.fin_ligne])}
                className="flex w-full items-center justify-between gap-2 rounded-lg px-2 py-1.5 text-left hover:bg-white/5">
                <span className="truncate font-mono text-[12.5px] text-cyan-100">
                  {f.qualifie}<span className="text-slate-500">({f.parametres.map((p) => p.nom).join(", ")})</span>
                </span>
                <span className="flex shrink-0 items-center gap-2 text-[10.5px] text-slate-500">
                  {f.recursive && <span className="text-violet-300">récursive</span>}
                  <span>CC {f.complexite}</span>
                  <span>L{f.ligne}</span>
                </span>
              </button>
            ))}
            {(r.structure.fonctions ?? []).length === 0 && <div className="text-sm text-slate-500">Aucune fonction : script linéaire.</div>}
            <div className="flex flex-wrap gap-1.5 pt-2 text-[11px] text-slate-400">
              <span className="rounded-md bg-white/5 px-2 py-0.5">{r.structure.boucles} boucle(s)</span>
              <span className="rounded-md bg-white/5 px-2 py-0.5">{r.structure.conditions} condition(s)</span>
              <span className="rounded-md bg-white/5 px-2 py-0.5">{r.structure.try} try</span>
              <span className="rounded-md bg-white/5 px-2 py-0.5">{r.structure.comprehensions} compréhension(s)</span>
              {(r.structure.imports ?? []).map((i) => <span key={i.module + i.ligne} className="rounded-md bg-white/5 px-2 py-0.5 font-mono">import {i.module}</span>)}
            </div>
          </div>
        </Card>
        <Card>
          <SectionTitle icon={<AlertTriangle className="size-4" />}>À garder en tête</SectionTitle>
          <ul className="space-y-2 text-[12.5px] leading-snug text-slate-400">
            {r.avertissements.map((w, i) => (
              <li key={i} className="flex gap-2 text-amber-100/80"><span className="mt-1.5 size-1 shrink-0 rounded-full bg-amber-300" />{w}</li>
            ))}
            {r.limites.slice(0, 3).map((w, i) => (
              <li key={"l" + i} className="flex gap-2"><span className="mt-1.5 size-1 shrink-0 rounded-full bg-slate-500" />{w}</li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="flex items-center justify-between border-b border-white/5 py-1">
      <span className="text-slate-500">{label}</span>
      <span className="font-medium tabular-nums text-slate-200">{value}</span>
    </div>
  );
}
