/**
 * Phase 0 frozen contract — hand-mirrored from backend/app/schemas.py.
 * Both files must stay in sync. Do not change shapes here without
 * broadcasting to Agent 1 (backend) and Agent 2 (LangGraph).
 */

// --- Node / Graph -----------------------------------------------------------

export type NodeStatus =
  | 'locked'
  | 'gap'
  | 'in_progress'
  | 'mastered'
  | 'recommended';

export interface Node {
  id: string;
  label: string;
  status: NodeStatus;
}

export interface Edge {
  source: string;
  target: string;
}

// --- Onboarding ---------------------------------------------------------------

export interface Question {
  id: string;
  text: string;
  options: string[];
  difficulty: 'easy' | 'medium' | 'hard';
}

// --- Templates ------------------------------------------------------------------

export type TemplateId = 'text_mcq' | 'interactive_slider' | 'code_playground';

export interface TemplateConfig {
  template_id: TemplateId;
  config: Record<string, any>;
}

// --- Shared: node status update payload -----------------------------------------

export interface NodeStatusUpdate {
  id: string;
  status: NodeStatus;
}

// --- POST /api/onboarding/start ---------------------------------------------------

export interface OnboardingStartRequest {
  learning_goal: string;
}

export interface OnboardingStartResponse {
  question: Question;
}

// --- POST /api/onboarding/answer -------------------------------------------------

export interface OnboardingAnswerRequest {
  question_id: string;
  selected_option: string;
  step: number;
  history: any[];
  learning_goal?: string | null;
}

export interface OnboardingAnswerResponse {
  next_question: Question | null;
  nodes: Node[];
  edges: Edge[];
  confidence_score: number;
  recommended_next_node_id: string | null;
}

// --- POST /api/lesson/start -------------------------------------------------------

export interface LessonStartRequest {
  node_id: string;
}

export interface LessonStartResponse {
  explanation: string;
  template: TemplateConfig;
}

// --- POST /api/lesson/answer -------------------------------------------------------

export interface LessonAnswerRequest {
  node_id: string;
  question_id: string;
  selected_option: string;
}

export interface LessonAnswerResponse {
  correct: boolean;
  misconception: string | null;
  template: TemplateConfig | null;
  node_status_update: NodeStatusUpdate | null;
  confidence_score: number;
  recommended_next_node_id: string | null;
}

// --- POST /api/chat/freetext -------------------------------------------------------

export interface ChatFreetextRequest {
  node_id: string | null;
  message: string;
  history: any[];
}

export interface ChatFreetextResponse {
  reply: string;
  template: TemplateConfig | null;
  node_status_update: NodeStatusUpdate | null;
}

// --- GET /api/health -------------------------------------------------------------

export interface HealthResponse {
  status: 'ok';
}
