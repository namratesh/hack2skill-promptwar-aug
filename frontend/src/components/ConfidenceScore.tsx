import { useEffect, useRef } from 'react';
import { useCountUp } from 'react-countup';
import { RadialBarChart, RadialBar, PolarAngleAxis } from 'recharts';
import { useLearnerStore } from '@/store/learnerStore';
import { cn } from '@/lib/utils';

const GAUGE_SIZE = 44;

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

  const gaugeColor = rising ? '#16a34a' : 'hsl(var(--primary))';

  return (
    <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-card border border-border shadow-sm">
      <span className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
        Confidence
      </span>
      <div className="relative shrink-0" style={{ width: GAUGE_SIZE, height: GAUGE_SIZE }}>
        <RadialBarChart
          width={GAUGE_SIZE}
          height={GAUGE_SIZE}
          innerRadius="72%"
          outerRadius="100%"
          barSize={5}
          data={[{ value: confidenceScore }]}
          startAngle={90}
          endAngle={-270}
        >
          <PolarAngleAxis type="number" domain={[0, 100]} angleAxisId={0} tick={false} />
          <RadialBar
            background={{ fill: 'hsl(var(--muted))' }}
            dataKey="value"
            cornerRadius={GAUGE_SIZE / 2}
            fill={gaugeColor}
            isAnimationActive={false}
          />
        </RadialBarChart>
        <span
          ref={ref}
          className={cn(
            'absolute inset-0 flex items-center justify-center text-[10px] font-bold tabular-nums',
            rising ? 'text-green-600' : 'text-foreground',
          )}
        />
      </div>
      {rising && <span className="text-green-500 text-xs">▲</span>}
    </div>
  );
}
