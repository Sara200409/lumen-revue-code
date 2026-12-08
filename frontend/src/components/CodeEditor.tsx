import Editor, { type OnMount } from "@monaco-editor/react";
import { useEffect, useRef } from "react";
import { monaco } from "../lib/monaco";
import type { Constat } from "../lib/types";
import { TYPE_META } from "../lib/ui";

interface Props {
  value: string;
  onChange: (v: string) => void;
  findings?: Constat[];
  focusLines?: [number, number] | null;
  traceLine?: number | null;
  onSubmit?: () => void;
  readOnly?: boolean;
  height?: string;
}

export default function CodeEditor({
  value, onChange, findings = [], focusLines, traceLine, onSubmit, readOnly, height = "100%",
}: Props) {
  const editorRef = useRef<monaco.editor.IStandaloneCodeEditor | null>(null);
  const decoRef = useRef<monaco.editor.IEditorDecorationsCollection | null>(null);
  const submitRef = useRef(onSubmit);
  submitRef.current = onSubmit;

  const onMount: OnMount = (editor) => {
    editorRef.current = editor as unknown as monaco.editor.IStandaloneCodeEditor;
    decoRef.current = editorRef.current.createDecorationsCollection([]);
    editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => submitRef.current?.());
  };

  // Décorations : constats, ligne ciblée, ligne de la trace
  useEffect(() => {
    const ed = editorRef.current;
    const coll = decoRef.current;
    if (!ed || !coll) return;
    const lineCount = ed.getModel()?.getLineCount() ?? 1;
    const clamp = (n: number) => Math.max(1, Math.min(n, lineCount));
    const decos: monaco.editor.IModelDeltaDecoration[] = [];
    const seen = new Set<number>();
    for (const f of findings) {
      const line = clamp(f.ligne);
      const md = `**${TYPE_META[f.type].label}** · ${f.titre}\n\n${f.description}\n\n_${f.code} · ${f.certitude === "elevee" ? "certitude élevée" : f.certitude === "moyenne" ? "certitude moyenne" : "certitude faible"}_`;
      decos.push({
        range: new monaco.Range(line, 1, line, 1),
        options: {
          isWholeLine: true,
          className: seen.has(line) ? undefined : `deco-line-${f.type}`,
          glyphMarginClassName: seen.has(line) ? undefined : `deco-glyph deco-glyph-${f.type}`,
          hoverMessage: { value: md },
          overviewRuler: { color: TYPE_META[f.type].ring, position: monaco.editor.OverviewRulerLane.Right },
        },
      });
      seen.add(line);
    }
    if (focusLines) {
      decos.push({
        range: new monaco.Range(clamp(focusLines[0]), 1, clamp(focusLines[1]), 1),
        options: { isWholeLine: true, className: "deco-line-focus" },
      });
      ed.revealLinesInCenterIfOutsideViewport(clamp(focusLines[0]), clamp(focusLines[1]));
    }
    if (traceLine) {
      decos.push({
        range: new monaco.Range(clamp(traceLine), 1, clamp(traceLine), 1),
        options: { isWholeLine: true, className: "deco-trace" },
      });
    }
    coll.set(decos);
  }, [findings, focusLines, traceLine, value]);

  return (
    <Editor
      height={height}
      language="python"
      theme="lumen"
      value={value}
      onChange={(v) => onChange(v ?? "")}
      onMount={onMount}
      loading={<div className="p-6 text-sm text-slate-500">Chargement de l'éditeur…</div>}
      options={{
        readOnly,
        fontFamily: "'JetBrains Mono Variable', ui-monospace, monospace",
        fontLigatures: true,
        fontSize: 13.5,
        lineHeight: 22,
        minimap: { enabled: false },
        glyphMargin: true,
        scrollBeyondLastLine: false,
        smoothScrolling: true,
        cursorBlinking: "smooth",
        cursorSmoothCaretAnimation: "on",
        renderLineHighlight: "all",
        padding: { top: 14, bottom: 14 },
        tabSize: 4,
        insertSpaces: true,
        automaticLayout: true,
        bracketPairColorization: { enabled: true },
        guides: { indentation: true, bracketPairs: false },
        scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8, useShadows: false },
        overviewRulerBorder: false,
        hideCursorInOverviewRuler: true,
        fixedOverflowWidgets: true,
        stickyScroll: { enabled: false },
      }}
    />
  );
}
