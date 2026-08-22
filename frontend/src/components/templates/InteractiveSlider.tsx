import { useMemo, useState } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { cn } from '@/lib/utils';

export interface SliderConfig {
  question_id?: string;
  label?: string;
  caption?: string;
  min?: number;
  max?: number;
  step?: number;
  unit?: string;
  optimal_min?: number;
  optimal_max?: number;
  default_value?: number;
}

interface Props {
  config: SliderConfig;
  onSubmit: (questionId: string, value: number) => void;
  disabled?: boolean;
}

const DIVERGE_THRESHOLD = 300;

function buildLossTrace(sliderValue: number, max: number) {
  const lr = (sliderValue / max) * 1.5; // maps slider range to a learning-rate multiplier
  let x = 10;
  const points: { step: number; loss: number }[] = [{ step: 0, loss: round(x * x) }];
  for (let t = 1; t <= 14; t++) {
    x = x - lr * (2 * x);
    const loss = Number.isFinite(x) ? round(x * x) : DIVERGE_THRESHOLD * 2;
    points.push({ step: t, loss: Math.min(loss, DIVERGE_THRESHOLD * 2) });
    // Stop early once it's clearly diverging so the chart shows a sharp
    // upward break instead of a misleading flat plateau.
    if (loss > DIVERGE_THRESHOLD) break;
  }
  return points;
}

function round(v: number) {
  return Math.round(v * 100) / 100;
}

function formatCompact(v: number) {
  if (v >= 1000) return `${(v / 1000).toFixed(1)}k`;
  return `${v}`;
}

function num(v: number | undefined, fallback: number): number {
  return typeof v === 'number' && Number.isFinite(v) ? v : fallback;
}

export default function InteractiveSlider({ config, onSubmit, disabled }: Props) {
  const min = num(config.min, 0);
  const max = num(config.max, 10);
  const step = num(config.step, 1);
  const defaultValue = num(config.default_value, Math.round((min + max) / 2));
  const optimalMin = num(config.optimal_min, min + step);
  const optimalMax = num(config.optimal_max, max - step);

  const [value, setValue] = useState<number>(defaultValue);
  const isOptimal = value >= optimalMin && value <= optimalMax;
  const trace = useMemo(() => buildLossTrace(value, max || 1), [value, max]);

  return (
    <div className="rounded-xl border border-border bg-card p-5 shadow-sm">
      <div className="flex items-baseline justify-between mb-1">
        <h3 className="text-sm font-semibold text-foreground">{config.label || 'Adjust the value'}</h3>
        <span className="text-sm font-mono font-bold text-blue-600">
          {value}
          {config.unit ?? ''}
        </span>
      </div>
      <p className="text-xs text-muted-foreground mb-4">{config.caption}</p>

      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        disabled={disabled}
        onChange={(e) => setValue(Number(e.target.value))}
        className="w-full accent-blue-600 mb-4"
      />

      <div className="h-40 mb-3">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={trace} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
            <XAxis dataKey="step" tick={{ fontSize: 10 }} label={{ value: 'step', fontSize: 10, position: 'insideBottom', offset: -2 }} />
            <YAxis tick={{ fontSize: 10 }} width={40} tickFormatter={formatCompact} />
            <Tooltip
              formatter={(v: unknown) => (typeof v === 'number' ? v.toFixed(1) : String(v))}
              labelFormatter={(l) => `step ${l}`}
            />
            <Line
              type="monotone"
              dataKey="loss"
              stroke={isOptimal ? '#16a34a' : '#dc2626'}
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <p
        className={cn(
          'text-xs font-medium mb-3',
          isOptimal ? 'text-green-600' : 'text-red-600',
        )}
      >
        {isOptimal
          ? 'Loss curve is converging smoothly — this looks stable.'
          : value > optimalMax
            ? 'Loss is diverging — the step size is too large.'
            : 'Loss is barely moving — the step size is too small.'}
      </p>

      <button
        onClick={() => onSubmit(config.question_id ?? 'slider', value)}
        disabled={disabled}
        className="w-full px-4 py-2.5 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700 transition-colors disabled:opacity-50"
      >
        Check my answer
      </button>
    </div>
  );
}
