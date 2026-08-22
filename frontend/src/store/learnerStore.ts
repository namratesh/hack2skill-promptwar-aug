/**
 * SKILLS.md §6 Zustand schema, patched per AGENTS_PLAN.md Phase 0:
 * NodeStatus gains 'locked' (the grey/undiagnosed state shown after Q2).
 * Persisted to localStorage so a judge's accidental refresh reloads the
 * knowledge graph perfectly (SKILLS.md §5 "Local Persistence").
 */
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { Node, Edge, NodeStatus, TemplateId, TemplateConfig } from '@/types/api';

// Defined here (not in types/api.ts) to avoid colliding with a concurrent
// workstream editing that file. Used by the free-text chat panel to give
// conversation history a persistent home in the global store.
export interface ChatMessage {
  role: 'user' | 'assistant';
  text: string;
  timestamp: number;
}

export interface LearnerStore {
  // Core Knowledge
  nodes: Node[];
  edges: Edge[];

  // Tracking
  confidenceScore: number;
  previousConfidenceScore: number; // Triggers animation

  // Misconception Interceptor
  activeMisconception: string | null;
  misconceptionTimestamp: number | null;

  // Celebrations
  lastMasteredNodeId: string | null;
  masteryTimestamp: number | null;
  showCelebration: boolean;
  recommendedNextNodeId: string | null;

  // UI State
  isLoading: boolean;
  currentTemplate: TemplateConfig | null;

  // Top-level navigation — persisted so a mid-demo refresh (SKILLS.md §5
  // "Local Persistence") drops the judge back into the lesson they were on
  // instead of resetting to onboarding Q1, even though the graph itself
  // would otherwise still be intact.
  uiPhase: 'onboarding' | 'learning';
  activeNodeId: string | null;

  // Pre-diagnostic topic selection — persisted so a mid-demo refresh doesn't
  // re-ask "what do you want to learn" once it's already been answered.
  learningGoal: string | null;

  // Free-text chat history — persisted so it survives node navigation and
  // page refresh, same as the rest of the learner state.
  chatHistory: ChatMessage[];

  // Actions
  updateNodeStatus: (id: string, status: NodeStatus) => void;
  setMisconception: (text: string) => void;
  dismissMisconception: () => void;
  setConfidenceScore: (score: number) => void;
  setTemplate: (template: TemplateConfig | null) => void;
  setNodesAndEdges: (nodes: Node[], edges: Edge[]) => void;
  setRecommendedNextNodeId: (id: string | null) => void;
  setLoading: (loading: boolean) => void;
  triggerCelebration: (nodeId: string) => void;
  dismissCelebration: () => void;
  goToLesson: (nodeId: string) => void;
  setLearningGoal: (goal: string) => void;
  addChatMessage: (msg: ChatMessage) => void;
  resetLearner: () => void;
}

const initialState = {
  nodes: [] as Node[],
  edges: [] as Edge[],
  confidenceScore: 0,
  previousConfidenceScore: 0,
  activeMisconception: null as string | null,
  misconceptionTimestamp: null as number | null,
  lastMasteredNodeId: null as string | null,
  masteryTimestamp: null as number | null,
  showCelebration: false,
  recommendedNextNodeId: null as string | null,
  isLoading: false,
  currentTemplate: null as TemplateConfig | null,
  uiPhase: 'onboarding' as 'onboarding' | 'learning',
  activeNodeId: null as string | null,
  learningGoal: null as string | null,
  chatHistory: [] as ChatMessage[],
};

export const useLearnerStore = create<LearnerStore>()(
  persist(
    (set) => ({
      ...initialState,

      updateNodeStatus: (id, status) =>
        set((state) => ({
          nodes: state.nodes.map((n) => (n.id === id ? { ...n, status } : n)),
        })),

      setMisconception: (text) =>
        set({ activeMisconception: text, misconceptionTimestamp: Date.now() }),

      dismissMisconception: () =>
        set({ activeMisconception: null, misconceptionTimestamp: null }),

      setConfidenceScore: (score) =>
        set((state) => ({
          previousConfidenceScore: state.confidenceScore,
          confidenceScore: score,
        })),

      setTemplate: (template) => set({ currentTemplate: template }),

      setNodesAndEdges: (nodes, edges) =>
        set((state) => ({
          nodes: nodes.length > 0 ? nodes : state.nodes,
          edges: edges.length > 0 ? edges : state.edges,
        })),

      setRecommendedNextNodeId: (id) => set({ recommendedNextNodeId: id }),

      setLoading: (loading) => set({ isLoading: loading }),

      triggerCelebration: (nodeId) =>
        set({ showCelebration: true, lastMasteredNodeId: nodeId, masteryTimestamp: Date.now() }),

      dismissCelebration: () => set({ showCelebration: false }),

      goToLesson: (nodeId) => set({ uiPhase: 'learning', activeNodeId: nodeId }),

      setLearningGoal: (goal) => set({ learningGoal: goal }),

      addChatMessage: (msg) =>
        set((state) => ({ chatHistory: [...state.chatHistory, msg] })),

      resetLearner: () => set({ ...initialState }),
    }),
    {
      name: 'aether-learner-store',
    },
  ),
);

// Also export the template-id-only setter shape expected verbatim by
// SKILLS.md §6 (`setTemplate: (template: TemplateId) => void`) for any
// callers that only have the id and a config object separately.
export function templateIdOf(template: TemplateConfig | null): TemplateId | null {
  return template?.template_id ?? null;
}
