import { useState } from 'react';
import type { Question } from '@/types/api';
import { onboardingStart } from '@/lib/api';
import { DEMO_LEARNING_GOALS } from '@/lib/fallbackContent';
import { useLearnerStore } from '@/store/learnerStore';
import { cn } from '@/lib/utils';

interface Props {
  onSelected: (question: Question) => void;
}

export default function TopicSelect({ onSelected }: Props) {
  const setLearningGoal = useLearnerStore((s) => s.setLearningGoal);
  const resetLearner = useLearnerStore((s) => s.resetLearner);
  const [otherText, setOtherText] = useState('');
  const [loading, setLoading] = useState(false);

  async function choose(goal: string) {
    if (!goal.trim() || loading) return;
    const trimmed = goal.trim();
    setLoading(true);
    resetLearner();
    setLearningGoal(trimmed);
    const res = await onboardingStart({ learning_goal: trimmed });
    setLoading(false);
    onSelected(res.question);
  }

  return (
    <div className="flex flex-col h-full px-6 py-8">
      <div className="mb-6">
        <span className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">
          Before we start
        </span>
      </div>

      <h2 className="text-lg font-semibold text-foreground mb-5 leading-snug">
        What do you want to learn today?
      </h2>

      <div className="flex flex-col gap-3">
        {DEMO_LEARNING_GOALS.map((opt) => (
          <button
            key={opt}
            onClick={() => choose(opt)}
            disabled={loading}
            className={cn(
              'text-left px-4 py-3 rounded-lg border-2 transition-all text-sm font-medium',
              'border-border bg-card hover:border-blue-300 hover:bg-blue-50/50',
              loading && 'opacity-40',
            )}
          >
            {opt}
          </button>
        ))}
      </div>

      <div className="mt-5 flex flex-col gap-2">
        <label className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">
          Other
        </label>
        <div className="flex gap-2">
          <input
            type="text"
            value={otherText}
            onChange={(e) => setOtherText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') choose(otherText);
            }}
            disabled={loading}
            placeholder="Type what you'd like to learn…"
            className="flex-1 px-4 py-3 rounded-lg border-2 border-border bg-card text-sm focus:outline-none focus:border-blue-500"
          />
          <button
            onClick={() => choose(otherText)}
            disabled={!otherText.trim() || loading}
            className="px-4 py-3 rounded-lg bg-blue-600 text-white font-semibold text-sm shadow hover:bg-blue-700 transition-colors disabled:opacity-50"
          >
            Go
          </button>
        </div>
      </div>

      {loading && (
        <p className="mt-4 text-xs text-muted-foreground animate-pulse">Preparing your diagnostic…</p>
      )}
    </div>
  );
}
