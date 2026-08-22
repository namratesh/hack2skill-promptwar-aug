/**
 * Fetch wrapper for the Phase 0 contract endpoints.
 *
 * Every call races a live fetch against a ~4.5s AbortController timeout —
 * slightly longer than the backend's own 4.0s asyncio.wait_for (Agent 1),
 * so on a slow/broken backend the *backend's* timeout error wins the race
 * and we get a clean fast HTTP error instead of the frontend aborting the
 * TCP connection first.
 *
 * On timeout, network error, or non-2xx, every function below resolves
 * with deterministic content from fallbackContent.ts instead of throwing.
 * Callers never need their own try/catch for the network path — this is
 * also what makes the whole app fully demoable with zero backend running.
 */
import type {
  OnboardingStartRequest,
  OnboardingStartResponse,
  OnboardingAnswerRequest,
  OnboardingAnswerResponse,
  LessonStartRequest,
  LessonStartResponse,
  LessonAnswerRequest,
  LessonAnswerResponse,
  ChatFreetextRequest,
  ChatFreetextResponse,
  Node,
  Edge,
} from '@/types/api';
import {
  FALLBACK_NODES,
  FALLBACK_LESSONS,
  FALLBACK_SLIDER_TEMPLATE,
  FALLBACK_CODE_PLAYGROUND_TEMPLATE,
  FALLBACK_FREETEXT_REPLY,
  FALLBACK_RECOMMENDED_NODE_ID,
  FALLBACK_NEXT_NODE_AFTER_MASTERY,
  FALLBACK_ONBOARDING_INITIAL_CONFIDENCE,
  FALLBACK_ONBOARDING_FINAL_CONFIDENCE,
  FALLBACK_POST_MASTERY_CONFIDENCE,
  nextOnboardingQuestion,
  ONBOARDING_Q1,
  ONBOARDING_Q2,
  isDemoLearningGoal,
  topicFallbackGraph,
} from '@/lib/fallbackContent';

export const API_BASE_URL =
  (import.meta as any).env?.VITE_API_BASE_URL || 'http://localhost:8000';

const TIMEOUT_MS = 4500;

async function postJson<TReq, TRes>(path: string, body: TReq): Promise<TRes> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  try {
    const res = await fetch(`${API_BASE_URL}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return (await res.json()) as TRes;
  } finally {
    clearTimeout(timer);
  }
}

// --- Slider config carries its own question_id so fallback grading can
// match it, same as the MCQ templates. Injected here rather than mutating
// the shared constant.
const SLIDER_QUESTION_ID = 'gd-slider-1';

function sliderTemplateWithId() {
  return {
    ...FALLBACK_SLIDER_TEMPLATE,
    config: { ...FALLBACK_SLIDER_TEMPLATE.config, question_id: SLIDER_QUESTION_ID },
  };
}

// --- Local fallback "graph diagnosis" subset used for the Q2 Graph Wake-Up --
// 2 gap (red) + 3 locked (grey) nodes, per SKILLS.md §4 step 3.
function diagnosedSubset(): { nodes: Node[]; edges: Edge[] } {
  const ids = ['gradient-descent', 'learning-rate', 'optimizers', 'chain-rule', 'backpropagation'];
  const gapIds = new Set(['gradient-descent', 'learning-rate']);
  const nodes: Node[] = FALLBACK_NODES.filter((n) => ids.includes(n.id)).map((n) => ({
    ...n,
    status: gapIds.has(n.id) ? 'gap' : 'locked',
  }));
  const edges: Edge[] = [
    { source: 'gradient-descent', target: 'learning-rate' },
    { source: 'gradient-descent', target: 'optimizers' },
    { source: 'chain-rule', target: 'backpropagation' },
  ];
  return { nodes, edges };
}

function finalGraph(): { nodes: Node[]; edges: Edge[] } {
  const { edges } = diagnosedSubset();
  const nodes: Node[] = FALLBACK_NODES.map((n) => {
    if (n.id === FALLBACK_RECOMMENDED_NODE_ID) return { ...n, status: 'recommended' as const };
    if (n.id === 'learning-rate') return { ...n, status: 'gap' as const };
    return { ...n, status: 'locked' as const };
  });
  return { nodes, edges };
}

// --- 0. POST /api/onboarding/start ------------------------------------------
// Fetches the real, topic-scoped first question instead of always defaulting
// to the static ONBOARDING_Q1 — same try/catch-to-fallback pattern as every
// other call in this file.

function fallbackOnboardingStart(_req: OnboardingStartRequest): OnboardingStartResponse {
  return { question: ONBOARDING_Q1 };
}

export async function onboardingStart(
  req: OnboardingStartRequest,
): Promise<OnboardingStartResponse> {
  try {
    return await postJson<OnboardingStartRequest, OnboardingStartResponse>(
      '/api/onboarding/start',
      req,
    );
  } catch {
    return fallbackOnboardingStart(req);
  }
}

// --- 1. POST /api/onboarding/answer -----------------------------------------

function fallbackOnboardingAnswer(req: OnboardingAnswerRequest): OnboardingAnswerResponse {
  // Custom "Other" topics must not fall back to Gradient Descent / Chain Rule.
  if (req.learning_goal && !isDemoLearningGoal(req.learning_goal)) {
    const next_question =
      req.step >= 5 ? null : nextOnboardingQuestion(req.step, 0);

    if (req.step >= 5) {
      const { nodes, edges, recommendedId } = topicFallbackGraph(req.learning_goal, 'full');
      return {
        next_question: null,
        nodes,
        edges,
        confidence_score: FALLBACK_ONBOARDING_FINAL_CONFIDENCE,
        recommended_next_node_id: recommendedId,
      };
    }

    if (req.step >= 2) {
      const { nodes, edges } = topicFallbackGraph(req.learning_goal, 'wake');
      return {
        next_question,
        nodes,
        edges,
        confidence_score: FALLBACK_ONBOARDING_INITIAL_CONFIDENCE,
        recommended_next_node_id: null,
      };
    }

    return {
      next_question,
      nodes: [],
      edges: [],
      confidence_score: FALLBACK_ONBOARDING_INITIAL_CONFIDENCE,
      recommended_next_node_id: null,
    };
  }

  // Figure out which option index the learner picked, to drive adaptive
  // branching to the next question (deterministic client-side heuristic).
  const allQuestions = [ONBOARDING_Q1, ONBOARDING_Q2];
  const asked = allQuestions.find((q) => q.id === req.question_id);
  const selectedIndex = asked ? asked.options.indexOf(req.selected_option) : 0;

  if (req.step >= 5) {
    const { nodes, edges } = finalGraph();
    return {
      next_question: null,
      nodes,
      edges,
      confidence_score: FALLBACK_ONBOARDING_FINAL_CONFIDENCE,
      recommended_next_node_id: FALLBACK_RECOMMENDED_NODE_ID,
    };
  }

  const next_question = nextOnboardingQuestion(req.step, selectedIndex === -1 ? 0 : selectedIndex);

  if (req.step === 2) {
    const { nodes, edges } = diagnosedSubset();
    return {
      next_question,
      nodes,
      edges,
      confidence_score: FALLBACK_ONBOARDING_INITIAL_CONFIDENCE,
      recommended_next_node_id: null,
    };
  }

  return {
    next_question,
    nodes: [],
    edges: [],
    confidence_score: FALLBACK_ONBOARDING_INITIAL_CONFIDENCE,
    recommended_next_node_id: null,
  };
}

export async function onboardingAnswer(
  req: OnboardingAnswerRequest,
): Promise<OnboardingAnswerResponse> {
  try {
    return await postJson<OnboardingAnswerRequest, OnboardingAnswerResponse>(
      '/api/onboarding/answer',
      req,
    );
  } catch {
    return fallbackOnboardingAnswer(req);
  }
}

// --- 2. POST /api/lesson/start -----------------------------------------------

function fallbackLessonStart(req: LessonStartRequest): LessonStartResponse {
  const lesson = FALLBACK_LESSONS[req.node_id] ?? FALLBACK_LESSONS['gradient-descent'];
  if (FALLBACK_LESSONS[req.node_id]) {
    return { explanation: lesson.explanation, template: lesson.template };
  }
  const label = req.node_id.replace(/_/g, ' ');
  return {
    explanation: `${label} is a core idea on your path. We'll build it from a concrete example, then check that the key distinction is solid.`,
    template: {
      template_id: 'text_mcq',
      config: {
        question_id: `${req.node_id}-mcq`,
        text: `Which statement best describes ${label}?`,
        options: [
          `The accurate description of ${label}`,
          'An unrelated distractor',
          'A common mix-up with a neighboring idea',
          'A definition of a different topic',
        ],
      },
    },
  };
}

export async function lessonStart(req: LessonStartRequest): Promise<LessonStartResponse> {
  try {
    return await postJson<LessonStartRequest, LessonStartResponse>('/api/lesson/start', req);
  } catch {
    return fallbackLessonStart(req);
  }
}

// --- 3. POST /api/lesson/answer -----------------------------------------------

function fallbackLessonAnswer(req: LessonAnswerRequest): LessonAnswerResponse {
  const lesson = FALLBACK_LESSONS[req.node_id];

  // MCQ grading path
  if (lesson && lesson.template.config.question_id === req.question_id) {
    const { options, correct_index, misconception_by_index } = lesson.template.config;
    const selectedIndex = (options as string[]).indexOf(req.selected_option);
    const correct = selectedIndex === correct_index;
    if (correct) {
      return {
        correct: true,
        misconception: null,
        template: null,
        node_status_update: { id: req.node_id, status: 'mastered' },
        confidence_score: FALLBACK_POST_MASTERY_CONFIDENCE,
        recommended_next_node_id: FALLBACK_NEXT_NODE_AFTER_MASTERY,
      };
    }
    const misconception =
      misconception_by_index?.[selectedIndex] ??
      'That’s not quite right — let’s try a different way of looking at this.';
    return {
      correct: false,
      misconception,
      template: sliderTemplateWithId(),
      node_status_update: { id: req.node_id, status: 'gap' },
      confidence_score: FALLBACK_ONBOARDING_INITIAL_CONFIDENCE,
      recommended_next_node_id: null,
    };
  }

  // Interactive-slider grading path (the adaptive pivot retry)
  if (req.question_id === SLIDER_QUESTION_ID) {
    const value = Number(req.selected_option);
    const { optimal_min, optimal_max } = FALLBACK_SLIDER_TEMPLATE.config;
    const correct = value >= optimal_min && value <= optimal_max;
    if (correct) {
      return {
        correct: true,
        misconception: null,
        template: null,
        node_status_update: { id: req.node_id, status: 'mastered' },
        confidence_score: FALLBACK_POST_MASTERY_CONFIDENCE,
        recommended_next_node_id: FALLBACK_NEXT_NODE_AFTER_MASTERY,
      };
    }
    return {
      correct: false,
      misconception:
        value < optimal_min
          ? 'Too low — training will crawl toward the minimum. Try a higher value.'
          : 'Too high — the update overshoots the minimum and can diverge. Try a lower value.',
      template: sliderTemplateWithId(),
      node_status_update: { id: req.node_id, status: 'gap' },
      confidence_score: FALLBACK_ONBOARDING_INITIAL_CONFIDENCE,
      recommended_next_node_id: null,
    };
  }

  // Unknown question — safe default
  return {
    correct: false,
    misconception: 'Let’s slow down and rebuild this from the fundamentals.',
    template: sliderTemplateWithId(),
    node_status_update: { id: req.node_id, status: 'gap' },
    confidence_score: FALLBACK_ONBOARDING_INITIAL_CONFIDENCE,
    recommended_next_node_id: null,
  };
}

export async function lessonAnswer(req: LessonAnswerRequest): Promise<LessonAnswerResponse> {
  try {
    return await postJson<LessonAnswerRequest, LessonAnswerResponse>('/api/lesson/answer', req);
  } catch {
    return fallbackLessonAnswer(req);
  }
}

// --- 4. POST /api/chat/freetext -----------------------------------------------

function fallbackChatFreetext(req: ChatFreetextRequest): ChatFreetextResponse {
  const msg = req.message.toLowerCase();
  if (msg.includes('learning rate') || msg.includes('high') || msg.includes('diverge')) {
    return {
      reply: FALLBACK_FREETEXT_REPLY,
      template: FALLBACK_CODE_PLAYGROUND_TEMPLATE,
      node_status_update: { id: 'learning-rate', status: 'gap' },
    };
  }
  return {
    reply:
      "Good question — I've noted that and it'll factor into your recommended path. Keep going with the current lesson, or ask me anything else.",
    template: null,
    node_status_update: null,
  };
}

export async function chatFreetext(req: ChatFreetextRequest): Promise<ChatFreetextResponse> {
  try {
    return await postJson<ChatFreetextRequest, ChatFreetextResponse>('/api/chat/freetext', req);
  } catch {
    return fallbackChatFreetext(req);
  }
}

// --- 5. GET /api/health --------------------------------------------------------

export async function isBackendReachable(): Promise<boolean> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 1500);
  try {
    const res = await fetch(`${API_BASE_URL}/api/health`, { signal: controller.signal });
    return res.ok;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

export { ONBOARDING_Q1 };
