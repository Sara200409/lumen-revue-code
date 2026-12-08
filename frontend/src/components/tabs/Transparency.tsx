import { BookOpen, Cpu, ExternalLink, FileSearch, ListChecks, ShieldCheck, Timer } from "lucide-react";
import type { Rapport } from "../../lib/types";
import { cx } from "../../lib/ui";
import { STEPS } from "../Pipeline";
import { Card, SectionTitle } from "../ui";

export default function Transparency({ r }: { r: Rapport }) {
  const maxMs = Math.max(...r.pipeline.map((p) => p.duree_ms ?? 0), 1);
  const checks: [string, boolean | null | undefined][] = [
    ["Code soumis syntaxiquement valide", r.syntaxe_valide],
    ["Version améliorée valide (ast.parse)", r.verification.code_ameliore_valide],
    ["Réponse du modèle au format JSON", r.verification.json_valide],
    ["Code proposé par le modèle valide", r.verification.code_modele_valide],
  ];
  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <SectionTitle icon={<Cpu className="size-4" />}>Moteur</SectionTitle>
          <div className="space-y-1.5 text-[13px]">
            <Row k="Moteur" v={r.moteur.nom} />
            <Row k="Modèle" v={r.moteur.modele} />
            {r.moteur.mode && <Row k="Mode de prompt" v={r.moteur.mode === "compact" ? "compact (petit modèle / CPU)" : "complet"} />}
            {r.moteur.jetons && <Row k="Jetons (entrée / sortie)" v={`${r.moteur.jetons.entree} / ${r.moteur.jetons.sortie}`} />}
            {r.moteur.duree_ms != null && <Row k="Durée de génération" v={`${(r.moteur.duree_ms / 1000).toFixed(1)} s`} />}
            <Row k="Analyse statique" v={r.analyse.ruff ? `AST maison + ${r.analyse.ruff}` : "AST maison"} />
            <Row k="Durée totale" v={`${r.duree_ms} ms`} />
          </div>
        </Card>
        <Card>
          <SectionTitle icon={<ShieldCheck className="size-4" />}>Vérifications (post-traitement)</SectionTitle>
          <ul className="space-y-1.5 text-[13px]">
            {checks.filter(([, v]) => v !== undefined && v !== null).map(([k, v]) => (
              <li key={k} className="flex items-center justify-between gap-3">
                <span className="text-slate-400">{k}</span>
                <span className={cx("rounded-md px-2 py-0.5 text-[11px]", v ? "bg-emerald-400/15 text-emerald-200" : "bg-rose-500/15 text-rose-200")}>{v ? "oui" : "non"}</span>
              </li>
            ))}
            {r.fusion_modele && (
              <li className="pt-1 text-[12px] text-slate-500">
                Fusion du modèle : {r.fusion_modele.constats_ajoutes} constat(s) et {r.fusion_modele.recommandations_ajoutees} recommandation(s) ajoutés — certitude plafonnée à « moyenne ».
              </li>
            )}
          </ul>
        </Card>
      </div>

      <Card>
        <SectionTitle icon={<Timer className="size-4" />}>Chronologie du pipeline</SectionTitle>
        <div className="space-y-2">
          {r.pipeline.map((p) => {
            const meta = STEPS.find((s) => s.id === p.etape);
            return (
              <div key={p.etape} className="grid grid-cols-[130px_1fr_70px] items-center gap-3 text-[12.5px]">
                <span className="text-slate-300">{meta?.nom ?? p.etape}</span>
                <div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-white/5">
                    <div className={cx("h-full rounded-full", p.statut === "ignore" ? "bg-slate-600" : "bg-gradient-to-r from-violet-400 to-cyan-300")}
                      style={{ width: `${Math.max(((p.duree_ms ?? 0) / maxMs) * 100, 1.5)}%` }} />
                  </div>
                  <div className="mt-0.5 text-[11.5px] text-slate-500">{p.resume}</div>
                </div>
                <span className="text-right font-mono tabular-nums text-slate-400">{p.duree_ms ?? 0} ms</span>
              </div>
            );
          })}
        </div>
      </Card>

      <Card>
        <SectionTitle icon={<BookOpen className="size-4" />} aside={<span className="text-[11px] text-slate-500">RAG · correspondance de règles + BM25</span>}>
          Règles de référence récupérées
        </SectionTitle>
        <div className="grid gap-2 md:grid-cols-2">
          {r.regles_utilisees.map((rule) => (
            <div key={rule.id} className="rounded-xl border border-white/8 bg-white/[0.025] p-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-[10.5px] uppercase tracking-[0.12em] text-cyan-300/70">{rule.source}</div>
                  <div className="text-[13.5px] font-medium text-slate-100">{rule.titre}</div>
                </div>
                <a href={rule.url} target="_blank" rel="noreferrer" className="text-slate-500 hover:text-cyan-300"><ExternalLink className="size-3.5" /></a>
              </div>
              <p className="mt-1 text-[12px] leading-snug text-slate-400">{rule.contenu}</p>
              <div className="mt-2 flex items-center gap-2 text-[10.5px] text-slate-500">
                <div className="h-1 w-16 overflow-hidden rounded-full bg-white/5"><div className="h-full bg-cyan-300" style={{ width: `${rule.score * 100}%` }} /></div>
                {rule.methode === "correspondance" ? "liée aux constats " + rule.constats.join(", ") : "pertinence lexicale"}
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <SectionTitle icon={<FileSearch className="size-4" />} aside={<span className="font-mono text-[11px] text-slate-500">{r.prompt.taille.toLocaleString("fr-FR")} caractères</span>}>
          Prompt envoyé au modèle {r.prompt.mode === "compact" && "(mode compact)"}
        </SectionTitle>
        <pre className="max-h-72 overflow-auto whitespace-pre-wrap rounded-xl border border-white/8 bg-ink-950/70 p-3 font-mono text-[11.5px] leading-relaxed text-slate-400">{r.prompt.apercu}</pre>
      </Card>

      <Card>
        <SectionTitle icon={<ListChecks className="size-4" />}>Limites et précautions d'usage</SectionTitle>
        <ul className="space-y-2 text-[13px] leading-relaxed text-slate-400">
          {r.limites.map((l, i) => <li key={i} className="flex gap-2"><span className="mt-2 size-1 shrink-0 rounded-full bg-violet-300" />{l}</li>)}
        </ul>
      </Card>
    </div>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-white/5 py-1">
      <span className="text-slate-500">{k}</span>
      <span className="text-right font-medium text-slate-200">{v}</span>
    </div>
  );
}
