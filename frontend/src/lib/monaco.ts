// Monaco embarqué localement (aucun CDN) : l'application fonctionne hors ligne.
import * as monaco from "monaco-editor/editor/editor.api";
import "monaco-editor/languages/definitions/python/register";
import EditorWorker from "monaco-editor/editor/editor.worker?worker";
import { loader } from "@monaco-editor/react";

(self as unknown as { MonacoEnvironment: monaco.Environment }).MonacoEnvironment = {
  getWorker: () => new EditorWorker(),
};

monaco.editor.defineTheme("lumen", {
  base: "vs-dark",
  inherit: true,
  rules: [
    { token: "comment", foreground: "5f6b85", fontStyle: "italic" },
    { token: "keyword", foreground: "c4a7ff" },
    { token: "string", foreground: "86efac" },
    { token: "number", foreground: "fdba74" },
    { token: "identifier", foreground: "e2e8f0" },
    { token: "type", foreground: "67e8f9" },
    { token: "delimiter", foreground: "94a3b8" },
  ],
  colors: {
    "editor.background": "#00000000",
    "editor.foreground": "#e2e8f0",
    "editorLineNumber.foreground": "#3b4257",
    "editorLineNumber.activeForeground": "#a78bfa",
    "editor.lineHighlightBackground": "#ffffff08",
    "editor.lineHighlightBorder": "#00000000",
    "editor.selectionBackground": "#8b5cf645",
    "editor.inactiveSelectionBackground": "#8b5cf622",
    "editorCursor.foreground": "#22d3ee",
    "editorIndentGuide.background1": "#ffffff0d",
    "editorIndentGuide.activeBackground1": "#ffffff22",
    "editorGutter.background": "#00000000",
    "editorWidget.background": "#10131c",
    "editorWidget.border": "#ffffff18",
    "editorHoverWidget.background": "#10131cf2",
    "editorHoverWidget.border": "#ffffff1f",
    "diffEditor.insertedTextBackground": "#34d39926",
    "diffEditor.removedTextBackground": "#fb718526",
    "diffEditor.insertedLineBackground": "#34d39912",
    "diffEditor.removedLineBackground": "#fb718512",
    "diffEditorGutter.insertedLineBackground": "#34d39922",
    "diffEditorGutter.removedLineBackground": "#fb718522",
    "scrollbarSlider.background": "#ffffff14",
    "scrollbarSlider.hoverBackground": "#ffffff22",
    "minimap.background": "#00000000",
  },
});

loader.config({ monaco });

export { monaco };
