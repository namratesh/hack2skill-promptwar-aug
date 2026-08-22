import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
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
      <motion.div
        role="group"
        aria-live="polite"
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.2, ease: 'easeOut' }}
        className="sticky top-0 z-20 inline-flex items-center gap-1.5 mx-4 mt-3 px-3 py-1.5 rounded-full bg-red-100 border border-red-300 text-red-700 text-xs font-semibold shadow-sm"
      >
        <button
          type="button"
          onClick={() => setShrunk(false)}
          className="inline-flex items-center gap-1.5 hover:opacity-80 transition-opacity"
          aria-label="Expand misconception detail"
          title="Click to expand"
        >
          <span aria-hidden="true">⚠️</span>
          <span>Misconception detected</span>
        </button>
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            dismissMisconception();
          }}
          aria-label="Dismiss misconception"
          className="ml-1 rounded-full hover:bg-red-300/60 w-4 h-4 flex items-center justify-center text-red-500"
        >
          ×
        </button>
      </motion.div>
    );
  }

  return (
    <motion.div
      role="alert"
      aria-live="assertive"
      aria-atomic="true"
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: 'easeOut' }}
      className={cn(
        'sticky top-0 z-20 mx-4 mt-3 rounded-xl border-2 border-red-400 bg-gradient-to-r from-red-50 to-orange-50 shadow-md px-4 py-3',
        'flex items-start gap-3 transition-all duration-300',
      )}
    >
      <span className="text-xl leading-none mt-0.5" aria-hidden="true">⚠️</span>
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
    </motion.div>
  );
}
