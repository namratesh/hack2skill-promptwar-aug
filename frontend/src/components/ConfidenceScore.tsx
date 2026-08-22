import { useEffect, useRef } from 'react';
import { useCountUp } from 'react-countup';
import { useLearnerStore } from '@/store/learnerStore';
import { cn } from '@/lib/utils';

export default function ConfidenceScore() {
  const confidenceScore = useLearnerStore((s) => s.confidenceScore);
  const previousConfidenceScore = useLearnerStore((s) => s.previousConfidenceScore);
  const rising = confidenceScore > previousConfidenceScore;

  const ref = useRef<HTMLSpanElement>(null);
  const mounted = useRef(false);

  const { update } = useCountUp({
    ref: ref as React.RefObject<HTMLElement>,
    start: previousConfidenceScore,
    end: confidenceScore,
    duration: 1.1,
    decimals: 0,
    suffix: '%',
  });

  // The underlying useCountUp hook's own reinitialize effect intentionally
  // does not watch `end` (that's the <CountUp/> component's job, which we
  // can't use directly here — see git history / build notes on a bundler
  // CJS/ESM interop issue with its default export). Drive re-animation on
  // every score change explicitly instead.
  useEffect(() => {
    if (!mounted.current) {
      mounted.current = true;
      return;
    }
    update(confidenceScore);
  }, [confidenceScore, update]);

  return (
    <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-white border border-border shadow-sm">
      <span className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
        Confidence
      </span>
      <span
        ref={ref}
        className={cn(
          'text-base font-bold tabular-nums',
          rising ? 'text-green-600' : 'text-foreground',
        )}
      />
      {rising && <span className="text-green-500 text-xs">▲</span>}
    </div>
  );
}
