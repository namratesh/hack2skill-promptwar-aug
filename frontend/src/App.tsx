import { useEffect, useRef, useState } from 'react';
import KnowledgeGraph from '@/components/KnowledgeGraph';
import OnboardingWizard from '@/components/OnboardingWizard';
import ChatPanel from '@/components/ChatPanel';
import ConfidenceScore from '@/components/ConfidenceScore';
import Login from '@/components/Login';
import { useLearnerStore } from '@/store/learnerStore';
import { useAuthStore } from '@/store/authStore';
import { isBackendReachable } from '@/lib/api';
import { cn } from '@/lib/utils';
import { Sun, Moon } from 'lucide-react';
import { AnimatePresence, motion } from 'framer-motion';

const THEME_STORAGE_KEY = 'aether-theme';

function App() {
  // uiPhase/activeNodeId live in the persisted store (not local state) so a
  // mid-demo browser refresh (SKILLS.md §5 "Local Persistence") resumes
  // exactly where the judge left off instead of resetting to onboarding Q1.
  const uiPhase = useLearnerStore((s) => s.uiPhase);
  const activeNodeId = useLearnerStore((s) => s.activeNodeId);
  const nodes = useLearnerStore((s) => s.nodes);
  const recommendedNextNodeId = useLearnerStore((s) => s.recommendedNextNodeId);
  const resetLearner = useLearnerStore((s) => s.resetLearner);
  const goToLesson = useLearnerStore((s) => s.goToLesson);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const authUsername = useAuthStore((s) => s.username);
  const logout = useAuthStore((s) => s.logout);

  const leftPanelRef = useRef<HTMLElement>(null);

  const [isDark, setIsDark] = useState(() => {
    const stored = localStorage.getItem(THEME_STORAGE_KEY);
    if (stored) return stored === 'dark';
    return window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false;
  });
  useEffect(() => {
    document.documentElement.classList.toggle('dark', isDark);
    localStorage.setItem(THEME_STORAGE_KEY, isDark ? 'dark' : 'light');
  }, [isDark]);

  const [backendLive, setBackendLive] = useState<boolean | null>(null);
  useEffect(() => {
    isBackendReachable().then(setBackendLive);
  }, []);

  // Move focus into the left panel whenever its content swaps (onboarding ->
  // lesson, or navigating between lesson nodes) so screen reader/keyboard
  // users land on the new content instead of a stale focus target.
  useEffect(() => {
    leftPanelRef.current?.focus();
  }, [uiPhase, activeNodeId]);

  // A click on the recommended node jumps straight into the lesson view,
  // mirroring "User clicks the Blue node" (SKILLS.md §4 step 6). Gated on
  // the diagnostic path already existing so an early click mid-onboarding
  // (on a 'gap' node diagnosed after Q2) doesn't jump ahead of the script.
  useEffect(() => {
    function onNodeClick(e: Event) {
      const id = (e as CustomEvent<string>).detail;
      const node = nodes.find((n) => n.id === id);
      if (!node) return;
      if (node.status === 'locked') return; // undiagnosed — nothing to open yet
      if (uiPhase === 'onboarding' && node.status !== 'recommended') return;
      goToLesson(id);
    }
    window.addEventListener('aether:node-click', onNodeClick);
    return () => window.removeEventListener('aether:node-click', onNodeClick);
  }, [nodes, uiPhase, goToLesson]);

  function handleOnboardingFinished() {
    if (recommendedNextNodeId) goToLesson(recommendedNextNodeId);
  }

  function handleContinue(nextNodeId: string) {
    goToLesson(nextNodeId);
  }

  if (!isAuthenticated) {
    return <Login />;
  }

  return (
    <div className="h-screen w-screen flex flex-col bg-background">
      <header className="flex items-center justify-between px-6 py-3 border-b border-border bg-card shrink-0">
        <div className="flex items-center gap-2">
          <span className="text-lg font-bold tracking-tight text-foreground">Aether</span>
          <span className="text-xs text-muted-foreground">Adaptive Learning Intelligence</span>
        </div>
        <div className="flex items-center gap-3">
          {backendLive !== null && (
            <span
              title={backendLive ? 'Connected to live backend' : 'Backend unreachable — showing demo content'}
              aria-label={backendLive ? 'Connected to live backend' : 'Backend unreachable, showing demo content'}
              className="flex items-center gap-1.5 text-[11px] font-medium text-muted-foreground"
            >
              <span
                className={cn(
                  'w-1.5 h-1.5 rounded-full',
                  backendLive ? 'bg-green-500' : 'bg-amber-500',
                )}
                aria-hidden="true"
              />
              {backendLive ? 'Live' : 'Demo content'}
            </span>
          )}
          <ConfidenceScore />
          <span className="text-xs text-muted-foreground">Logged in as {authUsername}</span>
          <button
            onClick={logout}
            className="text-xs text-muted-foreground hover:text-foreground underline underline-offset-2"
          >
            Log out
          </button>
          <button
            onClick={resetLearner}
            className="text-xs text-muted-foreground hover:text-foreground underline underline-offset-2"
          >
            Reset demo
          </button>
          <button
            onClick={() => setIsDark((d) => !d)}
            aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            className="p-1.5 rounded-full text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
          >
            {isDark ? <Sun size={14} /> : <Moon size={14} />}
          </button>
        </div>
      </header>

      <main className="flex-1 flex overflow-hidden">
        <section
          ref={leftPanelRef}
          tabIndex={-1}
          className="relative w-[420px] shrink-0 border-r border-border bg-card overflow-hidden outline-none"
        >
          {/* No `mode="wait"` here on purpose: ChatPanel's lesson fetch fires
              in a useEffect on mount, so the incoming panel must mount
              immediately (overlapping the outgoing panel's exit animation)
              instead of waiting for it — otherwise the fetch, and the
              skeleton loader, would visibly lag behind the click. */}
          <AnimatePresence initial={false}>
            <motion.div
              key={uiPhase === 'onboarding' || !activeNodeId ? 'onboarding' : `lesson-${activeNodeId}`}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0, pointerEvents: 'auto' }}
              exit={{ opacity: 0, y: -8, pointerEvents: 'none' }}
              transition={{ duration: 0.25, ease: 'easeOut' }}
              className="absolute inset-0 flex flex-col h-full min-h-0"
            >
              {uiPhase === 'onboarding' || !activeNodeId ? (
                <OnboardingWizard onFinished={handleOnboardingFinished} />
              ) : (
                <ChatPanel nodeId={activeNodeId} onContinue={handleContinue} />
              )}
            </motion.div>
          </AnimatePresence>
        </section>

        <section className="flex-1 p-4 overflow-hidden">
          <KnowledgeGraph />
        </section>
      </main>
    </div>
  );
}

export default App;
