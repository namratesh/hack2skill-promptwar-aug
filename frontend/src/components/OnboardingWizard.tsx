import { useState } from 'react';
import type { Question } from '@/types/api';
import { onboardingAnswer } from '@/lib/api';
import { ONBOARDING_Q1 } from '@/lib/fallbackContent';
import { useLearnerStore } from '@/store/learnerStore';
import { cn } from '@/lib/utils';
import TopicSelect from './TopicSelect';

interface Props {
  onFinished: () => void;
}

export default function OnboardingWizard({ onFinished }: Props) {
  const learningGoal = useLearnerStore((s) => s.learningGoal);
  const [goalChosen, setGoalChosen] = useState(!!learningGoal);

  const [step, setStep] = useState(1);
  const [question, setQuestion] = useState<Question>(ONBOARDING_Q1);
  const [history, setHistory] = useState<any[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  const setNodesAndEdges = useLearnerStore((s) => s.setNodesAndEdges);
  const setConfidenceScore = useLearnerStore((s) => s.setConfidenceScore);
  const setRecommendedNextNodeId = useLearnerStore((s) => s.setRecommendedNextNodeId);
  const recommendedNextNodeId = useLearnerStore((s) => s.recommendedNextNodeId);

  if (!goalChosen) {
    return <TopicSelect onSelected={() => setGoalChosen(true)} />;
  }

  async function handleSelect(option: string) {
    if (submitting) return;
    setSelected(option);
    setSubmitting(true);
    const newHistory = [...history, { question_id: question.id, selected_option: option }];
    setHistory(newHistory);

    const res = await onboardingAnswer({
      question_id: question.id,
      selected_option: option,
      step,
      history: newHistory,
    });

    if (res.nodes.length > 0) {
      setNodesAndEdges(res.nodes, res.edges);
    }
    setConfidenceScore(res.confidence_score);
    if (res.recommended_next_node_id) {
      setRecommendedNextNodeId(res.recommended_next_node_id);
    }

    setSubmitting(false);
    setSelected(null);

    if (res.next_question) {
      setQuestion(res.next_question);
      setStep((s) => s + 1);
    } else {
      setDone(true);
    }
  }

  if (done) {
    return (
      <div className="flex flex-col items-center justify-center gap-4 h-full text-center px-6">
        <div className="text-4xl">✅</div>
        <h2 className="text-xl font-semibold text-foreground">Diagnostic complete</h2>
        <p className="text-sm text-muted-foreground max-w-xs">
          We've mapped your knowledge and calculated your recommended learning path.
        </p>
        <button
          onClick={onFinished}
          disabled={!recommendedNextNodeId}
          className="mt-2 px-6 py-3 rounded-lg bg-blue-600 text-white font-semibold shadow hover:bg-blue-700 transition-colors disabled:opacity-50"
        >
          Start Learning →
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full px-6 py-8">
      <div className="mb-6">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">
            Question {step} of 5
          </span>
          <span
            className={cn(
              'text-[10px] px-2 py-0.5 rounded-full font-medium uppercase',
              question.difficulty === 'easy' && 'bg-green-100 text-green-700',
              question.difficulty === 'medium' && 'bg-yellow-100 text-yellow-700',
              question.difficulty === 'hard' && 'bg-red-100 text-red-700',
            )}
          >
            {question.difficulty}
          </span>
        </div>
        {learningGoal && (
          <p className="text-xs text-muted-foreground mb-2">Personalizing for: {learningGoal}</p>
        )}
        <div className="w-full h-1.5 bg-muted rounded-full overflow-hidden">
          <div
            className="h-full bg-blue-500 transition-all duration-500"
            style={{ width: `${((step - 1) / 5) * 100}%` }}
          />
        </div>
      </div>

      <h2 className="text-lg font-semibold text-foreground mb-5 leading-snug">{question.text}</h2>

      <div className="flex flex-col gap-3">
        {question.options.map((opt) => (
          <button
            key={opt}
            onClick={() => handleSelect(opt)}
            disabled={submitting}
            className={cn(
              'text-left px-4 py-3 rounded-lg border-2 transition-all text-sm font-medium',
              selected === opt
                ? 'border-blue-500 bg-blue-50 text-blue-700'
                : 'border-border bg-white hover:border-blue-300 hover:bg-blue-50/50',
              submitting && selected !== opt && 'opacity-40',
            )}
          >
            {opt}
          </button>
        ))}
      </div>

      {submitting && (
        <p className="mt-4 text-xs text-muted-foreground animate-pulse">Diagnosing your knowledge…</p>
      )}
    </div>
  );
}
