import { useEffect, useState } from 'react';
import { useLearnerStore } from '@/store/learnerStore';
import { lessonStart, lessonAnswer } from '@/lib/api';
import MisconceptionBanner from '@/components/MisconceptionBanner';
import CelebrationCard from '@/components/CelebrationCard';
import TextMcq from '@/components/templates/TextMcq';
import InteractiveSlider from '@/components/templates/InteractiveSlider';
import CodePlayground from '@/components/templates/CodePlayground';
import FreeTextInput from '@/components/FreeTextInput';
import ConversationHistory from '@/components/ConversationHistory';
import ErrorState from '@/components/ErrorState';

interface Props {
  nodeId: string;
  onContinue: (nextNodeId: string) => void;
}

function LessonSkeleton() {
  return (
    <div className="animate-pulse space-y-3">
      <div className="h-4 bg-muted rounded w-3/4" />
      <div className="h-4 bg-muted rounded w-full" />
      <div className="h-4 bg-muted rounded w-5/6" />
      <div className="h-32 bg-muted rounded-xl mt-4" />
    </div>
  );
}

export default function ChatPanel({ nodeId, onContinue }: Props) {
  const [explanation, setExplanation] = useState('');
  const [lessonLoading, setLessonLoading] = useState(true);
  const [lessonError, setLessonError] = useState(false);
  const [retryKey, setRetryKey] = useState(0);
  const [grading, setGrading] = useState(false);
  const [chatTyping, setChatTyping] = useState(false);

  const currentTemplate = useLearnerStore((s) => s.currentTemplate);
  const setTemplate = useLearnerStore((s) => s.setTemplate);
  const setMisconception = useLearnerStore((s) => s.setMisconception);
  const updateNodeStatus = useLearnerStore((s) => s.updateNodeStatus);
  const setConfidenceScore = useLearnerStore((s) => s.setConfidenceScore);
  const setRecommendedNextNodeId = useLearnerStore((s) => s.setRecommendedNextNodeId);
  const triggerCelebration = useLearnerStore((s) => s.triggerCelebration);
  const showCelebration = useLearnerStore((s) => s.showCelebration);
  const nodes = useLearnerStore((s) => s.nodes);

  const nodeLabel = nodes.find((n) => n.id === nodeId)?.label ?? nodeId;

  useEffect(() => {
    let cancelled = false;
    setLessonLoading(true);
    setLessonError(false);
    setTemplate(null);
    setExplanation('');
    lessonStart({ node_id: nodeId })
      .then((res) => {
        if (cancelled) return;
        setExplanation(res.explanation);
        setTemplate(res.template);
      })
      .catch(() => {
        if (cancelled) return;
        setLessonError(true);
      })
      .finally(() => {
        if (cancelled) return;
        setLessonLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nodeId, retryKey]);

  async function handleAnswer(questionId: string, selectedOption: string) {
    setGrading(true);
    try {
      const res = await lessonAnswer({ node_id: nodeId, question_id: questionId, selected_option: selectedOption });

      if (res.node_status_update) {
        updateNodeStatus(res.node_status_update.id, res.node_status_update.status);
      }
      setConfidenceScore(res.confidence_score);
      if (res.recommended_next_node_id) {
        setRecommendedNextNodeId(res.recommended_next_node_id);
      }

      if (res.correct) {
        setTemplate(null);
        triggerCelebration(nodeId);
      } else {
        if (res.misconception) setMisconception(res.misconception);
        setTemplate(res.template);
      }
    } catch {
      setLessonError(true);
    } finally {
      setGrading(false);
    }
  }

  return (
    <div className="flex flex-col h-full min-h-0 overflow-hidden">
      <MisconceptionBanner />

      <div className="flex-1 min-h-0 overflow-y-auto px-6 py-5">
        <div className="flex items-center gap-2 mb-4">
          <span className="text-[10px] font-bold uppercase tracking-wide text-blue-600 bg-blue-100 px-2 py-0.5 rounded-full">
            Lesson
          </span>
          <h2 className="text-sm font-semibold text-foreground">{nodeLabel}</h2>
        </div>

        {lessonLoading ? (
          <LessonSkeleton />
        ) : lessonError ? (
          <ErrorState
            message="We couldn't load this lesson."
            onRetry={() => {
              setLessonError(false);
              setRetryKey((k) => k + 1);
            }}
          />
        ) : (
          <div className="space-y-4">
            <p className="text-sm text-foreground leading-relaxed">{explanation}</p>

            {currentTemplate?.template_id === 'text_mcq' && (
              <TextMcq config={currentTemplate.config as any} onAnswer={handleAnswer} disabled={grading} />
            )}
            {currentTemplate?.template_id === 'interactive_slider' && (
              <InteractiveSlider
                config={currentTemplate.config as any}
                onSubmit={(qid, value) => handleAnswer(qid, String(value))}
                disabled={grading}
              />
            )}
            {currentTemplate?.template_id === 'code_playground' && (
              <CodePlayground config={currentTemplate.config as any} />
            )}

            {showCelebration && <CelebrationCard onContinue={onContinue} />}
          </div>
        )}
      </div>

      <div className="shrink-0 border-t border-border bg-card z-10">
        <ConversationHistory typing={chatTyping} />
        <FreeTextInput nodeId={nodeId} onTypingChange={setChatTyping} />
      </div>
    </div>
  );
}
