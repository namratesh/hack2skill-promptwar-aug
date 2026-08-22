import { useState } from 'react';

export interface CodePlaygroundConfig {
  language: string;
  caption: string;
  code: string;
}

interface Props {
  config: CodePlaygroundConfig;
}

const CANNED_OUTPUT = `[10.0, -2.0, 0.4, -0.08, 0.016, -0.0032, ...]
# lr = 1.5 overshoots the minimum every step and oscillates —
# try lowering lr to ~0.1 to see stable convergence instead.`;

export default function CodePlayground({ config }: Props) {
  const [running, setRunning] = useState(false);
  const [output, setOutput] = useState<string | null>(null);

  function run() {
    setRunning(true);
    setOutput(null);
    setTimeout(() => {
      setOutput(CANNED_OUTPUT);
      setRunning(false);
    }, 550);
  }

  return (
    <div className="rounded-xl border border-border bg-white p-5 shadow-sm">
      <p className="text-xs text-muted-foreground mb-3">{config.caption}</p>
      <pre className="bg-gray-900 text-gray-100 text-xs rounded-lg p-4 overflow-x-auto mb-3">
        <code>{config.code}</code>
      </pre>
      <button
        onClick={run}
        disabled={running}
        className="px-4 py-2 rounded-lg bg-gray-900 text-white text-sm font-semibold hover:bg-gray-700 transition-colors disabled:opacity-50"
      >
        {running ? 'Running…' : '▶ Run'}
      </button>
      {output && (
        <pre className="mt-3 bg-gray-50 border border-border text-gray-700 text-xs rounded-lg p-3 overflow-x-auto whitespace-pre-wrap">
          {output}
        </pre>
      )}
    </div>
  );
}
