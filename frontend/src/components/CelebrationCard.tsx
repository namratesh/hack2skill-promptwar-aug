import { useEffect, useState } from 'react';
import { useLearnerStore } from '@/store/learnerStore';

interface Props {
  onContinue: (nextNodeId: string) => void;
}

export default function CelebrationCard({ onContinue }: Props) {
  const showCelebration = useLearnerStore((s) => s.showCelebration);
  const lastMasteredNodeId = useLearnerStore((s) => s.lastMasteredNodeId);
  const recommendedNextNodeId = useLearnerStore((s) => s.recommendedNextNodeId);
  const nodes = useLearnerStore((s) => s.nodes);
  const dismissCelebration = useLearnerStore((s) => s.dismissCelebration);

  const [showToast, setShowToast] = useState(false);

  useEffect(() => {
    if (!showCelebration) return;
    setShowToast(true);
    const t = setTimeout(() => setShowToast(false), 3000);
    return () => clearTimeout(t);
  }, [showCelebration]);

  if (!showCelebration) return null;

  const masteredLabel = nodes.find((n) => n.id === lastMasteredNodeId)?.label ?? 'this concept';
  const nextLabel = nodes.find((n) => n.id === recommendedNextNodeId)?.label ?? 'the next topic';

  return (
    <>
      {showToast && (
        <div className="fixed top-6 right-6 z-50 flex items-center gap-2 bg-green-600 text-white px-4 py-3 rounded-xl shadow-lg animate-in fade-in slide-in-from-top-2">
          <span className="text-lg">✅</span>
          <span className="text-sm font-semibold">{masteredLabel} mastered!</span>
        </div>
      )}

      <div className="mt-4 rounded-xl border-2 border-green-400 bg-gradient-to-br from-green-50 to-emerald-50 p-5 shadow-sm">
        <p className="text-sm font-bold text-green-700 mb-1">Concept Mastered! 🎉</p>
        <p className="text-sm text-green-800 mb-4">
          Next recommended: <span className="font-semibold">{nextLabel}</span>
        </p>
        <button
          onClick={() => {
            dismissCelebration();
            if (recommendedNextNodeId) onContinue(recommendedNextNodeId);
          }}
          className="px-5 py-2.5 rounded-lg bg-green-600 text-white text-sm font-semibold hover:bg-green-700 transition-colors"
        >
          Continue →
        </button>
      </div>
    </>
  );
}
