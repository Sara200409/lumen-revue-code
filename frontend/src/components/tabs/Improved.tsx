import { DiffEditor } from "@monaco-editor/react";
import { motion } from "motion/react";
import {
  ArrowRight, Bot, Check, CheckCircle2, Copy, Cpu, Download, FlaskConical, Replace, ShieldAlert,
  XCircle,
} from "lucide-react";
import { useState } from "react";
import type { Rapport, TestRun } from "../../lib/types";
import { cx, scoreColor } from "../../lib/ui";
import { Card, SectionTitle } from "../ui";

export default function Improved({ r, onApply }: { r: Rapport; onApply: (code: string) => void }) {
  const hasModel = !!r.versions.modele;
  const [version, setVersion] = useState<"expert" | "modele">("expert");
  const [copied, setCopied] = useState(false);
  const code = (version === "modele" ? r.versions.modele : r.versions.expert) ?? r.code_ameliore;

  if (!code) {
    return (
      <Card className="py-14 text-center">
        <CheckCircle2 className="mx-auto mb-3 size-10 text-emerald-300" />
        <div className="text-lg font-medium text-white">{r.syntaxe_valide ? "Aucune réécriture nécessaire" : "Corrigez d'abord l'erreur de syntaxe"}</div>
        <p className="mx-auto mt-1 max-w-md text-sm text-slate-400">
          {r.syntaxe_valide ? "Les transformations automatiques sûres ne s'appliquent pas à ce code. Consultez les recommandations pour les améliorations qui demandent votre jugement." : "Une version améliorée ne peut être proposée que pour un code syntaxiquement valide."}
        </p>
      </Card>
    );
  }

  const copy = async () => {
    await navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  const download = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([code], { type: "text/x-python" }));
    a.download = "code_ameliore.py";
    a.click();
  };
  const changes = version === "modele"
    ? (r.fusion_modele?.changements_modele ?? []).map((d) => ({ description: d, lignes: [] as number[], comportement: null }))
    : r.changements;
  const behaviour = version === "modele" ? r.fusion_modele?.comportement_modele ?? [] : r.changements_de_comportement;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        {r.apres && version === "expert" && (
          <div className="flex items-center gap-3 rounded-2xl glass px-4 py-2.5">
            <span className="text-[12px] text-slate-400">Score</span>
            <span className="text-xl font-semibold tabular-nums" style={{ color: scoreColor(r.evaluation.score_global) }}>{r.evaluation.score_global}</span>
            <ArrowRight className="size-4 text-slate-500" />
            <motion.span initial={{ scale: 0.6, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={{ type: "spring", delay: 0.2 }}
              className="text-xl font-semibold tabular-nums" style={{ color: scoreColor(r.apres.score_global) }}>{r.apres.score_global}</motion.span>
            <span className="rounded-md bg-emerald-400/15 px-1.5 py-0.5 text-[11px] text-emerald-200">{r.apres.constats} constat(s) restant(s)</span>
          </div>
        )}
        {hasModel && (
          <div className="flex rounded-xl border border-white/10 bg-white/[0.03] p-1 text-[12px]">
            <button onClick={() => setVersion("expert")} className={cx("flex items-center gap-1.5 rounded-lg px-3 py-1.5", version === "expert" ? "bg-white/10 text-white" : "text-slate-400")}>
              <Cpu className="size-3.5" /> Moteur expert
            </button>
            <button onClick={() => setVersion("modele")} className={cx("flex items-center gap-1.5 rounded-lg px-3 py-1.5", version === "modele" ? "bg-violet-500/20 text-violet-100" : "text-slate-400")}>
              <Bot className="size-3.5" /> {r.moteur.modele}
            </button>
          </div>
        )}
        <div className="ml-auto flex gap-2">
          <ActionBtn onClick={copy} icon={copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}>{copied ? "Copié" : "Copier"}</ActionBtn>
          <ActionBtn onClick={download} icon={<Download className="size-3.5" />}>.py</ActionBtn>
          <ActionBtn onClick={() => onApply(code)} icon={<Replace className="size-3.5" />} primary>Utiliser cette version</ActionBtn>
        </div>
      </div>

      <div className="overflow-hidden rounded-2xl border border-white/10 bg-ink-950/70">
        <div className="grid grid-cols-2 border-b border-white/5 text-[11px] uppercase tracking-[0.14em] text-slate-500">
          <div className="px-4 py-2">Original</div>
          <div className="border-l border-white/5 px-4 py-2 text-emerald-300/80">Proposé · vérifié par ast</div>
        </div>
        <DiffEditor
          height={Math.min(Math.max((code.split("\n").length + 2) * 21, 220), 560)}
          language="python" theme="lumen" original={r.code} modified={code}
          options={{
            readOnly: true, renderSideBySide: true, minimap: { enabled: false }, fontSize: 12.5, lineHeight: 21,
            fontFamily: "'JetBrains Mono Variable', monospace", scrollBeyondLastLine: false, renderOverviewRuler: false,
            padding: { top: 10, bottom: 10 }, automaticLayout: true, useInlineViewWhenSpaceIsLimited: false, renderMarginRevertIcon: false,
            hideUnchangedRegions: { enabled: false }, diffWordWrap: "on", wordWrap: "on",
            scrollbar: { verticalScrollbarSize: 6, horizontalScrollbarSize: 6 },
          }}
        />
      </div>

      {behaviour.length > 0 && (
        <div className="rounded-2xl border border-amber-300/25 bg-amber-300/[0.06] p-4">
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-amber-100"><ShieldAlert className="size-4" /> Changements de comportement — à valider par vous</div>
          <ul className="space-y-1.5 text-[13px] leading-relaxed text-amber-50/80">
            {behaviour.map((b, i) => <li key={i} className="flex gap-2"><span className="mt-2 size-1 shrink-0 rounded-full bg-amber-300" />{b}</li>)}
          </ul>
        </div>
      )}

      <Card>
        <SectionTitle>Changements appliqués</SectionTitle>
        <ol className="space-y-2">
          {changes.map((c, i) => (
            <motion.li key={i} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.04 }} className="flex items-start gap-3">
              <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-emerald-400/15 text-emerald-300"><Check className="size-3" strokeWidth={3} /></span>
              <span className="text-[13.5px] text-slate-300">{c.description}{c.lignes.length > 0 && <span className="ml-2 font-mono text-[11px] text-slate-500">L{c.lignes.join(", ")}</span>}</span>
            </motion.li>
          ))}
        </ol>
      </Card>

      {r.tests && r.tests.active && (
        <Card>
          <SectionTitle icon={<FlaskConical className="size-4" />} aside={<span className="text-[11px] text-slate-500">mode {r.tests.original?.mode ?? "isolé"}</span>}>
            Tests exécutés dans un bac à sable
          </SectionTitle>
          {r.tests.comparaison && (
            <div className={cx("mb-3 rounded-xl px-3 py-2 text-[13px]", r.tests.comparaison.comportement_preserve ? "bg-emerald-400/10 text-emerald-100" : "bg-rose-500/10 text-rose-100")}>
              {r.tests.comparaison.comportement_preserve ? "Comportement préservé : aucun test qui réussissait n'échoue avec la version améliorée." : `Régression : ${r.tests.comparaison.regressions.join(", ")}`}
              {r.tests.comparaison.corriges.length > 0 && ` Tests corrigés : ${r.tests.comparaison.corriges.join(", ")}.`}
            </div>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            <TestCol title="Original" run={r.tests.original} />
            <TestCol title="Amélioré" run={r.tests.ameliore ?? undefined} />
          </div>
        </Card>
      )}
    </div>
  );
}

function TestCol({ title, run }: { title: string; run?: TestRun }) {
  if (!run) return null;
  return (
    <div className="rounded-xl border border-white/8 bg-white/[0.02] p-3">
      <div className="mb-2 flex items-center justify-between text-[12px]">
        <span className="font-medium text-slate-200">{title}</span>
        <span className={cx("tabular-nums", run.reussis === run.total && run.total > 0 ? "text-emerald-300" : "text-amber-300")}>{run.reussis}/{run.total}</span>
      </div>
      {run.erreur_chargement && <div className="text-[12px] text-rose-300">{run.erreur_chargement}</div>}
      <ul className="space-y-1">
        {run.tests.map((t) => (
          <li key={t.nom} className="flex items-start gap-2 font-mono text-[12px]">
            {t.statut === "reussi" ? <CheckCircle2 className="mt-0.5 size-3.5 shrink-0 text-emerald-300" /> : <XCircle className="mt-0.5 size-3.5 shrink-0 text-rose-300" />}
            <span className="text-slate-300">{t.nom}{t.message && <span className="block text-[11px] text-rose-200/70">{t.message}</span>}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function ActionBtn({ children, onClick, icon, primary }: { children: React.ReactNode; onClick: () => void; icon: React.ReactNode; primary?: boolean }) {
  return (
    <button onClick={onClick}
      className={cx("flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-[12px] transition",
        primary ? "border-emerald-300/30 bg-emerald-400/15 text-emerald-100 hover:bg-emerald-400/25" : "border-white/10 bg-white/[0.04] text-slate-300 hover:bg-white/10")}>
      {icon}{children}
    </button>
  );
}
