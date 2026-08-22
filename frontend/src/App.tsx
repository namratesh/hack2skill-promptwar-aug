import { useEffect } from 'react';
import KnowledgeGraph from '@/components/KnowledgeGraph';
import OnboardingWizard from '@/components/OnboardingWizard';
import ChatPanel from '@/components/ChatPanel';
import ConfidenceScore from '@/components/ConfidenceScore';
import Login from '@/components/Login';
import { useLearnerStore } from '@/store/learnerStore';
import { useAuthStore } from '@/store/authStore';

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
      <header className="flex items-center justify-between px-6 py-3 border-b border-border bg-white shrink-0">
        <div className="flex items-center gap-2">
          <span className="text-lg font-bold tracking-tight text-foreground">Aether</span>
          <span className="text-xs text-muted-foreground">Adaptive Learning Intelligence</span>
        </div>
        <div className="flex items-center gap-3">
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
        </div>
      </header>

      <main className="flex-1 flex overflow-hidden">
        <section className="w-[420px] shrink-0 border-r border-border bg-white overflow-hidden flex flex-col">
          {uiPhase === 'onboarding' || !activeNodeId ? (
            <OnboardingWizard onFinished={handleOnboardingFinished} />
          ) : (
            <ChatPanel nodeId={activeNodeId} onContinue={handleContinue} />
          )}
        </section>

        <section className="flex-1 p-4 overflow-hidden">
          <KnowledgeGraph />
        </section>
      </main>
    </div>
  );
}

export default App;
