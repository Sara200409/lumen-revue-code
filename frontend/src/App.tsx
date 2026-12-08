import { AnimatePresence, motion } from "motion/react";
import {
  AlertTriangle, BookOpenText, Braces, Bug, ChevronDown, Clock3, Cpu, FileJson, FileText, FileUp, FlaskConical,
  History, LayoutDashboard, Lightbulb, Loader2, Play, ScrollText, Sparkles, Square, Trash2, Wand2, X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent } from "react";
import CodeEditor from "./components/CodeEditor";
import EmptyState from "./components/EmptyState";
import Pipeline, { LiveTokens } from "./components/Pipeline";
import Explanation from "./components/tabs/Explanation";
import Findings from "./components/tabs/Findings";
import Improved from "./components/tabs/Improved";
import Overview from "./components/tabs/Overview";
import Recommendations from "./components/tabs/Recommendations";
import Transparency from "./components/tabs/Transparency";
import { getEngines, getExamples, streamReview } from "./lib/api";
import { download, loadHistory, pushHistory, toMarkdown, type HistoryItem } from "./lib/export";
import type { Exemple, Moteur, Niveau, PipelineStep, Rapport } from "./lib/types";
import { NIVEAUX, cx, scoreColor } from "./lib/ui";

type Tab = "apercu" | "explication" | "constats" | "recos" | "ameliore" | "transparence";

const TABS: { id: Tab; label: string; icon: typeof Bug }[] = [
  { id: "apercu", label: "Vue d'ensemble", icon: LayoutDashboard },
  { id: "explication", label: "Explication", icon: ScrollText },
  { id: "constats", label: "Constats", icon: Bug },
  { id: "recos", label: "Recommandations", icon: Lightbulb },
  { id: "ameliore", label: "Code amélioré", icon: Wand2 },
  { id: "transparence", label: "Transparence", icon: BookOpenText },
];

const FALLBACK_CODE = `def moyenne(l):
    s = 0
    for i in range(len(l)):
        s = s + l[i]
    return s / len(l)
`;

interface LlmState {
  modele: string;
  mode: string;
  texte: string;
  n: number;
  ms: number;
}

function Logo() {
  return (
    <div className="flex items-center gap-2.5">
      <div className="relative grid size-8 place-items-center rounded-[10px] bg-gradient-to-br from-violet-500 to-cyan-400 shadow-[0_0_24px_-4px_rgba(139,92,246,0.9)]">
        <Braces className="size-4 text-white" strokeWidth={2.4} />
      </div>
      <div className="leading-none">
        <div className="text-[15px] font-semibold tracking-tight text-white">Lumen</div>
        <div className="mt-0.5 text-[10.5px] text-slate-500">Revue de code Python · IA</div>
      </div>
    </div>
  );
}

function EngineSelect({ engines, value, onChange }: { engines: Moteur[]; value: string; onChange: (v: string) => void }) {
  const [open, setOpen] = useState(false);
  const current = value === "auto"
    ? { nom: "Automatique", modele: engines.find((e) => e.id !== "expert" && e.disponible)?.modele ?? "moteur expert" }
    : engines.find((e) => e.id === value);
  const llmOk = engines.some((e) => e.id !== "expert" && e.disponible);
  const items = [
    { id: "auto", nom: "Automatique", description: "Hybride : analyse statique + meilleur LLM disponible.", disponible: true, modele: "" } as Moteur,
    ...engines,
  ];
  return (
    <div className="relative">
      <button onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-3 py-1.5 text-[12.5px] text-slate-200 transition hover:border-white/20">
        <span className={cx("size-1.5 rounded-full", llmOk ? "bg-emerald-400 shadow-[0_0_8px_#34d399]" : "bg-amber-400")} />
        <Cpu className="size-3.5 text-slate-400" />
        <span className="max-w-[200px] truncate">{current?.nom ?? value}</span>
        <span className="hidden max-w-[140px] truncate text-slate-500 md:inline">{current?.modele}</span>
        <ChevronDown className="size-3.5 text-slate-500" />
      </button>
      <AnimatePresence>
        {open && (
          <>
            <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
            <motion.div initial={{ opacity: 0, y: -6, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -6 }}
              className="absolute right-0 z-50 mt-2 w-[340px] overflow-hidden rounded-2xl border border-white/10 bg-ink-800/95 p-1.5 shadow-2xl backdrop-blur-xl">
              {items.map((e) => (
                <button key={e.id} disabled={!e.disponible}
                  onClick={() => { onChange(e.id); setOpen(false); }}
                  className={cx("flex w-full items-start gap-3 rounded-xl px-3 py-2.5 text-left transition",
                    e.disponible ? "hover:bg-white/[0.06]" : "cursor-not-allowed opacity-45",
                    value === e.id && "bg-violet-400/10 ring-1 ring-violet-300/25")}>
                  <span className={cx("mt-1.5 size-1.5 shrink-0 rounded-full", e.disponible ? "bg-emerald-400" : "bg-slate-600")} />
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 text-[13px] font-medium text-slate-100">
                      {e.nom}
                      {e.modele && <span className="truncate font-mono text-[10.5px] text-slate-500">{e.modele}</span>}
                    </div>
                    <div className="mt-0.5 text-[11.5px] leading-snug text-slate-400">{e.disponible ? e.description : e.raison ?? "Indisponible"}</div>
                  </div>
                </button>
              ))}
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}

function LevelSwitch({ value, onChange }: { value: Niveau; onChange: (n: Niveau) => void }) {
  return (
    <div className="relative flex rounded-xl border border-white/10 bg-white/[0.03] p-0.5">
      {NIVEAUX.map((n) => (
        <button key={n.id} title={n.hint} onClick={() => onChange(n.id)}
          className={cx("relative z-10 rounded-[10px] px-2.5 py-1 text-[12px] transition", value === n.id ? "text-white" : "text-slate-400 hover:text-slate-200")}>
          {value === n.id && (
            <motion.span layoutId="lvl" className="absolute inset-0 -z-10 rounded-[10px] bg-gradient-to-r from-violet-500/40 to-cyan-500/30 ring-1 ring-white/15"
              transition={{ type: "spring", stiffness: 420, damping: 34 }} />
          )}
          {n.label}
        </button>
      ))}
    </div>
  );
}

function HistoryDrawer({ open, items, onClose, onPick, onClear }: {
  open: boolean; items: HistoryItem[]; onClose: () => void; onPick: (h: HistoryItem) => void; onClear: () => void;
}) {
  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose} />
          <motion.aside initial={{ x: 380 }} animate={{ x: 0 }} exit={{ x: 380 }} transition={{ type: "spring", stiffness: 320, damping: 34 }}
            className="fixed right-0 top-0 z-50 flex h-full w-[360px] flex-col border-l border-white/10 bg-ink-850/95 backdrop-blur-xl">
            <div className="flex items-center justify-between border-b border-white/5 px-5 py-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-white"><History className="size-4" /> Historique</div>
              <div className="flex gap-1">
                {items.length > 0 && (
                  <button onClick={onClear} className="rounded-lg p-1.5 text-slate-500 hover:bg-white/5 hover:text-rose-300" title="Effacer"><Trash2 className="size-4" /></button>
                )}
                <button onClick={onClose} className="rounded-lg p-1.5 text-slate-400 hover:bg-white/5"><X className="size-4" /></button>
              </div>
            </div>
            <div className="flex-1 space-y-2 overflow-y-auto p-4">
              {items.length === 0 && <p className="text-sm text-slate-500">Aucune analyse pour l'instant. Elles restent uniquement dans ce navigateur.</p>}
              {items.map((h) => (
                <button key={h.id} onClick={() => onPick(h)}
                  className="w-full rounded-xl border border-white/5 bg-white/[0.02] p-3 text-left transition hover:border-violet-300/30 hover:bg-white/[0.05]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-mono text-[12px] text-slate-200">{h.titre}</span>
                    <span className="shrink-0 text-[13px] font-semibold tabular-nums" style={{ color: scoreColor(h.score) }}>{h.score} · {h.grade}</span>
                  </div>
                  <div className="mt-1 flex items-center gap-1.5 text-[11px] text-slate-500">
                    <Clock3 className="size-3" /> {new Date(h.date).toLocaleString("fr-FR")} · {h.niveau}
                  </div>
                </button>
              ))}
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}

function Background() {
  return (
    <div className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      <div className="absolute inset-0 grid-bg opacity-[0.35]" />
      <div className="absolute -left-40 -top-40 size-[640px] animate-aurora rounded-full bg-violet-600/20 blur-[120px]" />
      <div className="absolute -right-40 top-1/3 size-[560px] animate-aurora rounded-full bg-cyan-500/10 blur-[120px] [animation-delay:-6s]" />
      <div className="absolute bottom-[-200px] left-1/3 size-[520px] animate-aurora rounded-full bg-fuchsia-600/10 blur-[120px] [animation-delay:-12s]" />
    </div>
  );
}

function titleOf(code: string): string {
  const m = code.match(/^\s*(?:def|class)\s+(\w+)/m);
  return m ? m[1] : code.trim().split("\n")[0].slice(0, 32) || "programme";
}

export default function App() {
  const [code, setCode] = useState(FALLBACK_CODE);
  const [tests, setTests] = useState("");
  const [editorTab, setEditorTab] = useState<"code" | "tests">("code");
  const [niveau, setNiveau] = useState<Niveau>("etudiant");
  const [engines, setEngines] = useState<Moteur[]>([]);
  const [engine, setEngine] = useState("auto");
  const [examples, setExamples] = useState<Exemple[]>([]);
  const [apiDown, setApiDown] = useState(false);
  const [report, setReport] = useState<Rapport | null>(null);
  const [steps, setSteps] = useState<Record<string, PipelineStep>>({});
  const [running, setRunning] = useState(false);
  const [llm, setLlm] = useState<LlmState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("apercu");
  const [focus, setFocus] = useState<[number, number] | null>(null);
  const [traceLine, setTraceLine] = useState<number | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>(loadHistory);
  const [histOpen, setHistOpen] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [examplesOpen, setExamplesOpen] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    getEngines().then((d) => setEngines(d.moteurs)).catch(() => setApiDown(true));
    getExamples().then((ex) => {
      setExamples(ex);
      const fil = ex.find((e) => e.id === "fil-rouge");
      if (fil) { setCode(fil.code); setTests(fil.tests); }
    }).catch(() => setApiDown(true));
  }, []);

  const run = useCallback(async (override?: { code: string; tests: string }) => {
    const src = override?.code ?? code;
    const tst = override?.tests ?? tests;
    if (!src.trim()) { setError("Le code est vide : collez un programme Python."); return; }
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    setRunning(true); setError(null); setSteps({}); setLlm(null); setFocus(null); setTraceLine(null);
    setReport(null);
    try {
      await streamReview({ code: src, niveau, moteur: engine, tests: tst || undefined }, (ev) => {
        switch (ev.type) {
          case "etape":
            setSteps((s) => ({ ...s, [ev.etape]: ev }));
            break;
          case "llm_debut":
            setLlm({ modele: ev.modele, mode: ev.mode, texte: "", n: 0, ms: 0 });
            break;
          case "jetons":
            setLlm((l) => (l ? { ...l, texte: ev.texte, n: ev.n, ms: ev.duree_ms } : l));
            break;
          case "resultat":
            setReport(ev.rapport);
            if (!ev.rapport.provisoire) {
              setHistory(pushHistory({
                id: ev.rapport.id, date: ev.rapport.cree_le, titre: titleOf(src), score: ev.rapport.evaluation.score_global,
                grade: ev.rapport.evaluation.grade, code: src, tests: tst, niveau: ev.rapport.niveau,
              }));
            }
            break;
          case "erreur":
            setError(ev.message);
            break;
        }
      }, ctrl.signal);
    } catch (e) {
      if ((e as Error).name !== "AbortError") setError((e as Error).message || "Erreur réseau : le serveur est-il lancé ?");
    } finally {
      if (abortRef.current === ctrl) { setRunning(false); setLlm(null); }
    }
  }, [code, tests, niveau, engine]);

  const stop = () => { abortRef.current?.abort(); setRunning(false); setLlm(null); };

  const loadFile = async (f: File) => {
    if (!f.name.endsWith(".py") && f.type && !f.type.startsWith("text")) { setError("Seuls les fichiers .py sont acceptés."); return; }
    if (f.size > 200_000) { setError("Fichier trop volumineux (200 Ko maximum)."); return; }
    setCode(await f.text()); setEditorTab("code"); setReport(null);
  };
  const onDrop = (e: DragEvent) => {
    e.preventDefault(); setDragging(false);
    const f = e.dataTransfer.files[0];
    if (f) loadFile(f);
  };

  const pickExample = (ex: Exemple) => {
    setCode(ex.code); setTests(ex.tests); setNiveau(ex.niveau); setReport(null); setExamplesOpen(false); setEditorTab("code");
  };

  const onFocus = useCallback((l: [number, number]) => { setFocus(l); setEditorTab("code"); }, []);
  const lineCount = useMemo(() => code.split("\n").length, [code]);
  const showEmpty = !report && !running;
  const hasSteps = Object.keys(steps).length > 0;

  return (
    <div className="flex h-full flex-col">
      <Background />
      {/* Barre supérieure */}
      <header className="z-30 flex shrink-0 items-center justify-between gap-4 border-b border-white/[0.06] bg-ink-900/60 px-5 py-3 backdrop-blur-xl">
        <Logo />
        <div className="flex items-center gap-2.5">
          <div className="hidden lg:block"><LevelSwitch value={niveau} onChange={setNiveau} /></div>
          <EngineSelect engines={engines} value={engine} onChange={setEngine} />
          <button onClick={() => setHistOpen(true)} title="Historique"
            className="relative rounded-xl border border-white/10 bg-white/[0.04] p-2 text-slate-300 transition hover:border-white/20">
            <History className="size-4" />
            {history.length > 0 && <span className="absolute -right-1 -top-1 grid size-4 place-items-center rounded-full bg-violet-500 text-[9px] font-bold text-white">{history.length}</span>}
          </button>
        </div>
      </header>

      {apiDown && (
        <div className="flex items-center gap-2 border-b border-amber-400/20 bg-amber-400/10 px-5 py-2 text-[12.5px] text-amber-200">
          <AlertTriangle className="size-4" /> Le serveur d'analyse ne répond pas. Lancez le backend : <code className="font-mono">uvicorn app.main:app --port 8000</code>
        </div>
      )}

      <main className="grid min-h-0 flex-1 grid-cols-1 gap-4 overflow-hidden p-4 xl:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        {/* Colonne gauche : éditeur + pipeline */}
        <section className="flex min-h-[520px] min-w-0 flex-col gap-4 overflow-hidden">
          <div className="lg:hidden"><LevelSwitch value={niveau} onChange={setNiveau} /></div>
          <div
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            className={cx("relative flex min-h-0 flex-1 flex-col overflow-hidden rounded-2xl glass transition",
              dragging && "ring-2 ring-violet-400/60", running && "border-violet-400/30 shadow-[0_0_60px_-20px_rgba(139,92,246,0.7)]")}>
            <div className="flex items-center justify-between gap-2 border-b border-white/[0.06] px-3 py-2">
              <div className="flex items-center gap-1">
                <div className="mr-2 flex gap-1.5 pl-1">
                  <span className="size-2.5 rounded-full bg-rose-400/70" /><span className="size-2.5 rounded-full bg-amber-300/70" /><span className="size-2.5 rounded-full bg-emerald-400/70" />
                </div>
                {(["code", "tests"] as const).map((t) => (
                  <button key={t} onClick={() => setEditorTab(t)}
                    className={cx("flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[12px] transition",
                      editorTab === t ? "bg-white/[0.08] text-white" : "text-slate-400 hover:text-slate-200")}>
                    {t === "code" ? <><Braces className="size-3.5" /> programme.py</> : <><FlaskConical className="size-3.5" /> tests <span className="text-slate-500">(optionnel)</span></>}
                  </button>
                ))}
              </div>
              <div className="flex items-center gap-1">
                <div className="relative">
                  <button onClick={() => setExamplesOpen((o) => !o)}
                    className="flex items-center gap-1 rounded-lg px-2 py-1 text-[12px] text-slate-400 transition hover:bg-white/5 hover:text-slate-200">
                    <Sparkles className="size-3.5" /> Exemples <ChevronDown className="size-3" />
                  </button>
                  <AnimatePresence>
                    {examplesOpen && (
                      <>
                        <div className="fixed inset-0 z-40" onClick={() => setExamplesOpen(false)} />
                        <motion.div initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
                          className="absolute right-0 z-50 mt-1 w-72 rounded-xl border border-white/10 bg-ink-800/95 p-1 shadow-2xl backdrop-blur-xl">
                          {examples.map((ex) => (
                            <button key={ex.id} onClick={() => pickExample(ex)} className="w-full rounded-lg px-3 py-2 text-left hover:bg-white/[0.06]">
                              <div className="text-[12.5px] text-slate-100">{ex.titre}</div>
                              <div className="text-[11px] text-slate-500">{ex.description}</div>
                            </button>
                          ))}
                        </motion.div>
                      </>
                    )}
                  </AnimatePresence>
                </div>
                <button onClick={() => fileRef.current?.click()} title="Importer un fichier .py"
                  className="rounded-lg p-1.5 text-slate-400 transition hover:bg-white/5 hover:text-slate-200"><FileUp className="size-4" /></button>
                <input ref={fileRef} type="file" accept=".py,text/x-python,text/plain" hidden
                  onChange={(e) => { const f = e.target.files?.[0]; if (f) loadFile(f); e.target.value = ""; }} />
              </div>
            </div>

            <div className="relative min-h-0 flex-1">
              {editorTab === "code" ? (
                <CodeEditor value={code} onChange={setCode} findings={report?.constats} focusLines={focus} traceLine={traceLine} onSubmit={() => run()} />
              ) : (
                <CodeEditor value={tests} onChange={setTests} onSubmit={() => run()} />
              )}
              {dragging && (
                <div className="pointer-events-none absolute inset-0 grid place-items-center bg-violet-500/10 backdrop-blur-[2px]">
                  <div className="flex items-center gap-2 rounded-xl border border-violet-300/40 bg-ink-900/80 px-4 py-2 text-sm text-violet-100"><FileUp className="size-4" /> Déposez votre fichier .py</div>
                </div>
              )}
            </div>

            <div className="flex items-center justify-between gap-3 border-t border-white/[0.06] px-3 py-2.5">
              <div className="text-[11px] tabular-nums text-slate-500">
                {editorTab === "code" ? `${lineCount} ligne${lineCount > 1 ? "s" : ""} · Python 3` : "Fonctions test_* avec assert, exécutées dans un bac à sable"}
              </div>
              {running ? (
                <button onClick={stop} className="flex items-center gap-2 rounded-xl border border-white/15 bg-white/5 px-4 py-2 text-[13px] font-medium text-slate-200 transition hover:bg-white/10">
                  <Square className="size-3.5 fill-current" /> Arrêter
                </button>
              ) : (
                <button onClick={() => run()}
                  className="group relative flex items-center gap-2 overflow-hidden rounded-xl bg-gradient-to-r from-violet-500 to-cyan-500 px-4 py-2 text-[13px] font-semibold text-white shadow-[0_8px_30px_-8px_rgba(139,92,246,0.9)] transition hover:brightness-110">
                  <span className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/25 to-transparent transition-transform duration-700 group-hover:translate-x-full" />
                  <Play className="size-3.5 fill-current" /> Analyser
                  <kbd className="rounded bg-black/20 px-1 font-mono text-[10px] text-white/80">Ctrl ↵</kbd>
                </button>
              )}
            </div>
          </div>

          {(hasSteps || running) && (
            <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="shrink-0 rounded-2xl glass p-4">
              <Pipeline steps={steps} running={running} />
              <AnimatePresence>
                {llm && <LiveTokens text={llm.texte} n={llm.n} model={`${llm.modele} · ${llm.mode}`} ms={llm.ms} />}
              </AnimatePresence>
            </motion.div>
          )}
        </section>

        {/* Colonne droite : résultats */}
        <section className="flex min-h-[520px] min-w-0 flex-col overflow-hidden rounded-2xl glass">
          {error && (
            <div className="flex items-start gap-2 border-b border-rose-400/20 bg-rose-500/10 px-4 py-2.5 text-[13px] text-rose-200">
              <AlertTriangle className="mt-0.5 size-4 shrink-0" /> <span className="flex-1">{error}</span>
              <button onClick={() => setError(null)}><X className="size-4" /></button>
            </div>
          )}
          {showEmpty ? (
            <div className="min-h-0 flex-1 overflow-y-auto px-6">
              <EmptyState examples={examples} onPick={pickExample} onRun={() => {
                const fil = examples.find((e) => e.id === "fil-rouge");
                if (fil) { pickExample(fil); run({ code: fil.code, tests: fil.tests }); } else run();
              }} />
            </div>
          ) : !report ? (
            <div className="grid flex-1 place-items-center p-8">
              <div className="text-center">
                <div className="relative mx-auto mb-5 size-20">
                  <div className="absolute inset-0 animate-ping rounded-full bg-violet-500/20" />
                  <div className="absolute inset-2 animate-spin rounded-full border-2 border-transparent border-t-violet-400 border-r-cyan-400" />
                  <Braces className="absolute inset-0 m-auto size-6 text-violet-200" />
                </div>
                <div className="shimmer-text text-lg font-medium">Analyse du programme…</div>
                <p className="mt-1 text-[13px] text-slate-500">Prétraitement, analyse statique et recherche des règles.</p>
              </div>
            </div>
          ) : (
            <>
              <div className="flex shrink-0 items-center justify-between gap-2 border-b border-white/[0.06] px-2 pt-2">
                <nav className="flex gap-0.5 overflow-x-auto">
                  {TABS.map((t) => {
                    const count = t.id === "constats" ? report.constats.length : t.id === "recos" ? report.recommandations.length : null;
                    return (
                      <button key={t.id} onClick={() => setTab(t.id)}
                        className={cx("relative flex shrink-0 items-center gap-1.5 px-2.5 pb-2.5 pt-1.5 text-[12.5px] transition",
                          tab === t.id ? "text-white" : "text-slate-400 hover:text-slate-200")}>
                        <t.icon className="size-3.5" /> {t.label}
                        {count !== null && count > 0 && <span className="rounded-full bg-white/10 px-1.5 text-[10px] tabular-nums">{count}</span>}
                        {tab === t.id && <motion.span layoutId="tab" className="absolute inset-x-2 -bottom-px h-0.5 rounded-full bg-gradient-to-r from-violet-400 to-cyan-400" />}
                      </button>
                    );
                  })}
                </nav>
                <div className="flex shrink-0 gap-1 pb-2">
                  <button onClick={() => download(`revue-${titleOf(report.code)}.md`, toMarkdown(report))} title="Exporter en Markdown"
                    className="flex items-center gap-1 rounded-lg px-2 py-1 text-[11.5px] text-slate-400 hover:bg-white/5 hover:text-slate-200"><FileText className="size-3.5" /><span className="hidden min-[1800px]:inline">.md</span></button>
                  <button onClick={() => download(`revue-${titleOf(report.code)}.json`, JSON.stringify(report, null, 2), "application/json")} title="Exporter en JSON"
                    className="flex items-center gap-1 rounded-lg px-2 py-1 text-[11.5px] text-slate-400 hover:bg-white/5 hover:text-slate-200"><FileJson className="size-3.5" /><span className="hidden min-[1800px]:inline">.json</span></button>
                </div>
              </div>
              {report.provisoire && (
                <div className="flex items-center gap-2 border-b border-violet-300/10 bg-violet-500/[0.07] px-4 py-2 text-[12px] text-violet-100">
                  <Loader2 className="size-3.5 animate-spin" />
                  Rapport provisoire (analyse experte). Le modèle {report.moteur.modele} l'enrichit en ce moment…
                </div>
              )}
              <div className="min-h-0 flex-1 overflow-y-auto p-4">
                <AnimatePresence mode="wait">
                  <motion.div key={tab} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.18 }}>
                    {tab === "apercu" && <Overview r={report} onFocus={onFocus} />}
                    {tab === "explication" && <Explanation r={report} onFocus={onFocus} onTrace={setTraceLine} />}
                    {tab === "constats" && <Findings r={report} onFocus={onFocus} focused={focus} />}
                    {tab === "recos" && <Recommendations r={report} onFocus={onFocus} onShowFix={() => setTab("ameliore")} />}
                    {tab === "ameliore" && <Improved r={report} onApply={(c) => { setCode(c); setEditorTab("code"); setReport(null); setSteps({}); }} />}
                    {tab === "transparence" && <Transparency r={report} />}
                  </motion.div>
                </AnimatePresence>
              </div>
            </>
          )}
        </section>
      </main>

      <HistoryDrawer open={histOpen} items={history} onClose={() => setHistOpen(false)}
        onClear={() => { localStorage.removeItem("lumen.historique.v1"); setHistory([]); }}
        onPick={(h) => { setCode(h.code); setTests(h.tests); setNiveau(h.niveau as Niveau); setHistOpen(false); run({ code: h.code, tests: h.tests }); }} />
    </div>
  );
}
