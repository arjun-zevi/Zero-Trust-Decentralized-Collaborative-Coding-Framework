import MonacoEditor from "@monaco-editor/react";

export default function CodeEditor({ language, value, onChange }) {
  return (
    <div className="editor-shell">
      <MonacoEditor
        height="58vh"
        theme="vs-dark"
        language={language}
        value={value}
        onChange={(nextValue) => onChange(nextValue || "")}
        options={{
          minimap: { enabled: false },
          fontSize: 14,
          smoothScrolling: true,
          automaticLayout: true,
          scrollBeyondLastLine: false,
          padding: { top: 10, bottom: 10 }
        }}
      />
    </div>
  );
}
