import { useState } from 'react';
import { cn } from '@/lib/utils';

export interface TextMcqConfig {
  question_id: string;
  text: string;
  options: string[];
  correct_index?: number;
  misconception_by_index?: Record<number, string>;
}

interface Props {
  config: TextMcqConfig;
  onAnswer: (questionId: string, selectedOption: string) => void;
  disabled?: boolean;
}

export default function TextMcq({ config, onAnswer, disabled }: Props) {
  const [selected, setSelected] = useState<string | null>(null);

  function handleClick(opt: string) {
    if (disabled) return;
    setSelected(opt);
    onAnswer(config.question_id, opt);
  }

  return (
    <div className="rounded-xl border border-border bg-white p-5 shadow-sm">
      <h3 className="text-sm font-semibold text-foreground mb-4">{config.text}</h3>
      <div className="flex flex-col gap-2.5">
        {config.options.map((opt) => (
          <button
            key={opt}
            onClick={() => handleClick(opt)}
            disabled={disabled}
            className={cn(
              'text-left px-4 py-2.5 rounded-lg border-2 text-sm font-medium transition-all',
              selected === opt
                ? 'border-blue-500 bg-blue-50 text-blue-700'
                : 'border-border bg-white hover:border-blue-300 hover:bg-blue-50/40',
              disabled && selected !== opt && 'opacity-40',
            )}
          >
            {opt}
          </button>
        ))}
      </div>
    </div>
  );
}
