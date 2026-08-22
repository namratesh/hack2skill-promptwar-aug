import { useEffect, useState } from 'react';
import { cn } from '@/lib/utils';

export interface TextMcqConfig {
  question_id?: string;
  text?: string;
  question?: string;
  prompt?: string;
  options?: string[] | string;
  mcq_options?: string[];
  correct_index?: number;
  misconception_by_index?: Record<number, string>;
}

interface Props {
  config: TextMcqConfig;
  onAnswer: (questionId: string, selectedOption: string) => void;
  disabled?: boolean;
}

function optionList(config: TextMcqConfig): string[] {
  const raw = config.options ?? config.mcq_options;
  if (Array.isArray(raw)) return raw.map((o) => String(o).trim()).filter(Boolean);
  if (typeof raw === 'string' && raw.trim()) {
    return raw
      .split(/\n|(?=[A-D][).]\s)/)
      .map((s) => s.replace(/^[A-D][).]\s*/, '').trim())
      .filter(Boolean);
  }
  return [];
}

export default function TextMcq({ config, onAnswer, disabled }: Props) {
  const [selected, setSelected] = useState<string | null>(null);
  const options = optionList(config);
  const questionText =
    config.text || config.question || config.prompt || 'Which of these is correct?';
  const questionId = config.question_id || 'mcq';

  useEffect(() => {
    setSelected(null);
  }, [questionId, questionText, options.join('|')]);

  function handleClick(opt: string) {
    if (disabled) return;
    setSelected(opt);
    onAnswer(questionId, opt);
  }

  return (
    <div className="rounded-xl border border-border bg-card p-5 shadow-sm">
      <h3 className="text-sm font-semibold text-foreground mb-4">{questionText}</h3>
      {options.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          Answer choices didn’t load for this question. Ask in the box below, or pick another node on the graph.
        </p>
      ) : (
        <div className="flex flex-col gap-2.5">
          {options.map((opt) => (
            <button
              key={opt}
              type="button"
              onClick={() => handleClick(opt)}
              disabled={disabled}
              className={cn(
                'text-left px-4 py-2.5 rounded-lg border-2 text-sm font-medium transition-all',
                selected === opt
                  ? 'border-blue-500 bg-blue-50 text-blue-700'
                  : 'border-border bg-card text-foreground hover:border-blue-300 hover:bg-blue-50/40',
                disabled && selected !== opt && 'opacity-40',
              )}
            >
              {opt}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
