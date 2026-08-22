import { useEffect, useState } from 'react';

export interface CodePlaygroundConfig {
  language?: string;
  caption?: string;
  code?: string;
  starter_code?: string;
}

interface Props {
  config: CodePlaygroundConfig;
}

function starterFrom(config: CodePlaygroundConfig): string {
  const raw = (config.code || config.starter_code || '').replace(/^\n+/, '');
  if (raw.trim()) return raw;
  return `// Edit this, then press Run
console.log("Hello from JavaScript");
let value = 42;
console.log("value:", value, "type:", typeof value);
`;
}

function looksLikeJavaScript(code: string, language: string): boolean {
  const lang = language.toLowerCase();
  if (/(java)?script|typescript|^js$|^ts$/.test(lang)) return true;
  if (lang.includes('python') || lang === 'py') return false;
  return /console\.log|=>\s*|(\bconst |\blet |\bvar |\bfunction\b)/.test(code);
}

function runJavaScript(code: string): string {
  const logs: string[] = [];
  const format = (args: unknown[]) =>
    args
      .map((a) => {
        if (typeof a === 'string') return a;
        try {
          return JSON.stringify(a);
        } catch {
          return String(a);
        }
      })
      .join(' ');

  const fakeConsole = {
    log: (...args: unknown[]) => logs.push(format(args)),
    info: (...args: unknown[]) => logs.push(format(args)),
    warn: (...args: unknown[]) => logs.push(format(args)),
    error: (...args: unknown[]) => logs.push(format(args)),
  };

  try {
    const fn = new Function('console', `"use strict";\n${code}`);
    const result = fn(fakeConsole);
    if (result !== undefined) logs.push(String(result));
    return logs.join('\n') || '(ran with no output — use console.log(...) to print)';
  } catch (err) {
    return err instanceof Error ? `${err.name}: ${err.message}` : String(err);
  }
}

function runPythonish(code: string): string {
  const prints = [...code.matchAll(/print\s*\((.*)\)/g)];
  if (prints.length === 0) {
    return 'This playground runs JavaScript in the browser. Use console.log(...) or switch the snippet to JavaScript, then press Run.';
  }
  const lines: string[] = [];
  for (const m of prints) {
    const expr = (m[1] ?? '').trim();
    try {
      const jsExpr = expr
        .replace(/\bTrue\b/g, 'true')
        .replace(/\bFalse\b/g, 'false')
        .replace(/\bNone\b/g, 'null');
      const value = Function(`"use strict"; return (${jsExpr})`)();
      lines.push(typeof value === 'string' ? value : JSON.stringify(value));
    } catch {
      lines.push(expr);
    }
  }
  return lines.join('\n');
}

export default function CodePlayground({ config }: Props) {
  const [code, setCode] = useState(() => starterFrom(config));
  const [running, setRunning] = useState(false);
  const [output, setOutput] = useState<string | null>(null);

  useEffect(() => {
    setCode(starterFrom(config));
    setOutput(null);
  }, [config.code, config.starter_code, config.language, config.caption]);

  const language = config.language || 'javascript';

  function run() {
    setRunning(true);
    setOutput(null);
    window.setTimeout(() => {
      const source = code.trim();
      const result = !source
        ? 'Add some code above, then press Run.'
        : looksLikeJavaScript(source, language)
          ? runJavaScript(source)
          : runPythonish(source);
      setOutput(result);
      setRunning(false);
    }, 150);
  }

  return (
    <div className="rounded-xl border border-border bg-card p-5 shadow-sm">
      <p className="text-xs text-muted-foreground mb-3">
        {config.caption || 'Edit the code, then press Run.'}
      </p>
      <textarea
        value={code}
        onChange={(e) => setCode(e.target.value)}
        spellCheck={false}
        aria-label="Code editor"
        placeholder="// Type or edit code here, then press Run"
        className="w-full min-h-[160px] bg-gray-900 text-gray-100 text-xs font-mono rounded-lg p-4 mb-3 overflow-auto resize-y leading-relaxed focus:outline-none focus:ring-2 focus:ring-blue-400 placeholder:text-gray-500"
      />
      <button
        type="button"
        onClick={run}
        disabled={running}
        className="px-4 py-2 rounded-lg bg-gray-900 text-white text-sm font-semibold hover:bg-gray-700 transition-colors disabled:opacity-50"
      >
        {running ? 'Running…' : '▶ Run'}
      </button>
      {output !== null && (
        <pre className="mt-3 bg-muted border border-border text-foreground text-xs rounded-lg p-3 overflow-x-auto whitespace-pre-wrap">
          {output}
        </pre>
      )}
    </div>
  );
}
