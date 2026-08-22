import { useEffect, useState } from 'react';
import { useLearnerStore } from '@/store/learnerStore';
import { cn } from '@/lib/utils';

const SHRINK_AFTER_MS = 5000;

export default function MisconceptionBanner() {
  const activeMisconception = useLearnerStore((s) => s.activeMisconception);
  const misconceptionTimestamp = useLearnerStore((s) => s.misconceptionTimestamp);
  const dismissMisconception = useLearnerStore((s) => s.dismissMisconception);

  const [shrunk, setShrunk] = useState(false);

  useEffect(() => {
    if (!misconceptionTimestamp) return;
    setShrunk(false);
    const t = setTimeout(() => setShrunk(true), SHRINK_AFTER_MS);
    return () => clearTimeout(t);
  }, [misconceptionTimestamp]);

  if (!activeMisconception) return null;

  if (shrunk) {
    return (
      <button
        onClick={() => setShrunk(false)}
        className="sticky top-0 z-20 inline-flex items-center gap-1.5 mx-4 mt-3 px-3 py-1.5 rounded-full bg-red-100 border border-red-300 text-red-700 text-xs font-semibold shadow-sm hover:bg-red-200 transition-colors animate-in fade-in"
        title="Click to expand"
      >
        <span>⚠️</span>
        <span>Misconception detected</span>
        <span
          role="button"
          tabIndex={-1}
          onClick={(e) => {
            e.stopPropagation();
            dismissMisconception();
          }}
          className="ml-1 rounded-full hover:bg-red-300/60 w-4 h-4 flex items-center justify-center text-red-500"
        >
          ×
        </span>
      </button>
    );
  }

  return (
    <div
      className={cn(
        'sticky top-0 z-20 mx-4 mt-3 rounded-xl border-2 border-red-400 bg-gradient-to-r from-red-50 to-orange-50 shadow-md px-4 py-3',
        'flex items-start gap-3 transition-all duration-300',
      )}
    >
      <span className="text-xl leading-none mt-0.5">⚠️</span>
      <div className="flex-1">
        <p className="text-xs font-bold uppercase tracking-wide text-red-600 mb-0.5">
          Misconception Detected
        </p>
        <p className="text-sm text-red-800 leading-snug">{activeMisconception}</p>
      </div>
      <button
        onClick={dismissMisconception}
        className="text-red-400 hover:text-red-600 text-lg leading-none px-1"
        aria-label="Dismiss"
      >
        ×
      </button>
    </div>
  );
}
