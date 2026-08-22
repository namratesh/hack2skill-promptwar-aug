/**
 * The "Invisible" Resilience layer — SKILLS.md §5.
 *
 * All hardcoded content the UI falls back to when the live backend
 * (Agents 1/2) is slow, unreachable, or errors. This is also what powers
 * the fully offline demo path used to build/test the frontend before the
 * backend track lands — lib/api.ts uses this same data whenever a network
 * call fails, so there is no separate "mock mode" to keep in sync.
 *
 * Curriculum: a 10-node ML fundamentals graph (Linear Regression through
 * Optimizers), matching the "Gradient Descent" / "Chain Rule" / "Optimizer
 * vs Learning Rule" beats called out verbatim in SKILLS.md §4 and §8.
 */
import type {
  Node,
  Edge,
  Question,
  TemplateConfig,
} from '@/types/api';

// --- 1. The 10-node prerequisite knowledge graph -----------------------------

export const FALLBACK_NODES: Node[] = [
  { id: 'linear-regression', label: 'Linear Regression', status: 'locked' },
  { id: 'cost-function', label: 'Cost Function', status: 'locked' },
  { id: 'gradient-descent', label: 'Gradient Descent', status: 'locked' },
  { id: 'learning-rate', label: 'Learning Rate', status: 'locked' },
  { id: 'optimizers', label: 'Optimizers (SGD/Adam)', status: 'locked' },
  { id: 'activation-functions', label: 'Activation Functions', status: 'locked' },
  { id: 'neural-networks', label: 'Neural Networks', status: 'locked' },
  { id: 'chain-rule', label: 'Chain Rule', status: 'locked' },
  { id: 'backpropagation', label: 'Backpropagation', status: 'locked' },
  { id: 'overfitting', label: 'Overfitting & Regularization', status: 'locked' },
];

export const FALLBACK_EDGES: Edge[] = [
  { source: 'linear-regression', target: 'cost-function' },
  { source: 'cost-function', target: 'gradient-descent' },
  { source: 'gradient-descent', target: 'learning-rate' },
  { source: 'gradient-descent', target: 'optimizers' },
  { source: 'activation-functions', target: 'neural-networks' },
  { source: 'neural-networks', target: 'backpropagation' },
  { source: 'chain-rule', target: 'backpropagation' },
  { source: 'backpropagation', target: 'overfitting' },
];

// --- 2. The 5-question onboarding bank (deterministic adaptive branching) ----
// Q1/Q2 are fixed (easy -> medium). Q3-Q5 branch on whether the previous
// answer was the "strong" option (index 0) or not, mirroring the "adaptive
// difficulty based on previous answers" beat in SKILLS.md §4 step 4.

export const ONBOARDING_Q1: Question = {
  id: 'q1',
  text: 'What does a loss function measure?',
  options: [
    'How wrong the model’s predictions are',
    'How fast the model trains',
    'The number of layers in a network',
    'The size of the training dataset',
  ],
  difficulty: 'easy',
};

export const ONBOARDING_Q2: Question = {
  id: 'q2',
  text: 'Which technique minimizes a loss function by iteratively updating parameters in the direction of steepest descent?',
  options: ['Gradient Descent', 'Backpropagation', 'Cross-validation', 'One-hot Encoding'],
  difficulty: 'medium',
};

const ONBOARDING_Q3_STRONG: Question = {
  id: 'q3-strong',
  text: 'The learning rate primarily controls...',
  options: [
    'The step size taken during each parameter update',
    'The number of training epochs',
    'The number of hidden layers',
    'The choice of activation function',
  ],
  difficulty: 'hard',
};

const ONBOARDING_Q3_WEAK: Question = {
  id: 'q3-weak',
  text: 'True or False: A neural network needs at least one hidden layer to be called "deep."',
  options: ['True', 'False', 'Only for images', 'Only for text'],
  difficulty: 'easy',
};

const ONBOARDING_Q4_STRONG: Question = {
  id: 'q4-strong',
  text: 'The chain rule from calculus is used in backpropagation to...',
  options: [
    'Compute gradients of nested (composed) functions layer by layer',
    'Normalize input features',
    'Select the batch size',
    'Initialize the weights',
  ],
  difficulty: 'hard',
};

const ONBOARDING_Q4_WEAK: Question = {
  id: 'q4-weak',
  text: 'What is an "epoch" in model training?',
  options: [
    'One full pass through the training dataset',
    'A single weight update',
    'A type of activation function',
    'A regularization technique',
  ],
  difficulty: 'medium',
};

const ONBOARDING_Q5_STRONG: Question = {
  id: 'q5-strong',
  text: 'Which optimizer adapts its learning rate per-parameter using running estimates of gradient moments?',
  options: ['Adam', 'Vanilla SGD', 'Grid Search', 'PCA'],
  difficulty: 'hard',
};

const ONBOARDING_Q5_WEAK: Question = {
  id: 'q5-weak',
  text: 'Overfitting means a model...',
  options: [
    'Performs well on training data but poorly on unseen data',
    'Trains too quickly',
    'Has too few parameters',
    'Cannot converge at all',
  ],
  difficulty: 'medium',
};

/** index 0 == the "strong" answer for branching purposes (client-side only heuristic). */
export function nextOnboardingQuestion(step: number, selectedOptionIndex: number): Question | null {
  const strong = selectedOptionIndex === 0;
  if (step === 1) return ONBOARDING_Q2;
  if (step === 2) return strong ? ONBOARDING_Q3_STRONG : ONBOARDING_Q3_WEAK;
  if (step === 3) return strong ? ONBOARDING_Q4_STRONG : ONBOARDING_Q4_WEAK;
  if (step === 4) return strong ? ONBOARDING_Q5_STRONG : ONBOARDING_Q5_WEAK;
  return null; // step 5 -> onboarding complete
}

// --- 3. Fallback lesson content: 3 hardcoded explanation + MCQ objects -------
// Keyed by node_id. Used when /api/lesson/start times out / errors.

export interface FallbackLesson {
  explanation: string;
  template: TemplateConfig; // template_id: 'text_mcq'
}

export const FALLBACK_LESSONS: Record<string, FallbackLesson> = {
  'gradient-descent': {
    explanation:
      'Gradient Descent is how a model learns: it repeatedly nudges its parameters in the direction that most reduces the loss. Picture standing on a hill in fog and taking small steps downhill — each step is guided by the local slope (the gradient) until you reach the valley (the minimum loss).',
    template: {
      template_id: 'text_mcq',
      config: {
        question_id: 'gd-mcq-1',
        text: 'What actually controls how big each downhill step is during Gradient Descent?',
        options: ['The Optimizer', 'The Learning Rate', 'The Loss Function', 'The Batch Size'],
        correct_index: 1,
        misconception_by_index: {
          0: 'You confused the Optimizer with the Learning Rate. The Learning Rate is the scalar that sets step size; the Optimizer (e.g. SGD, Adam) is the algorithm that *uses* the learning rate to decide how to update parameters.',
          2: 'You confused the Loss Function with the Learning Rate. The Loss Function measures how wrong predictions are — it doesn’t control step size.',
          3: 'You confused Batch Size with the Learning Rate. Batch size affects how many examples you average per step, not how large each step is.',
        },
      },
    },
  },
  'backpropagation': {
    explanation:
      'Backpropagation is the chain rule applied layer by layer. Once the loss is computed at the output, backprop walks backward through the network, multiplying local derivatives together to figure out exactly how much each weight contributed to the error. For example, in a tiny 2-layer network if the output error is 2, the last layer’s local derivative is 0.5, and the hidden layer’s local derivative is 3, the gradient reaching that hidden weight is 2 × 0.5 × 3 = 3 — each layer just multiplies in its own local slope.',
    template: {
      template_id: 'text_mcq',
      config: {
        question_id: 'bp-mcq-1',
        text: 'Backpropagation relies on which mathematical rule to compute gradients through layers?',
        options: ['Chain Rule', 'Bayes’ Rule', 'Product Rule of probability', 'L’Hopital’s Rule'],
        correct_index: 0,
        misconception_by_index: {
          1: 'You confused Backpropagation with probabilistic inference. Backprop is calculus (the Chain Rule), not Bayesian updating.',
          2: 'You confused this with probability theory. Backprop composes derivatives via the Chain Rule, not probability rules.',
          3: 'You confused this with limit evaluation. L’Hopital’s Rule solves indeterminate limits, not gradient composition.',
        },
      },
    },
  },
  'chain-rule': {
    explanation:
      'The Chain Rule lets you differentiate a composition of functions: if y = f(g(x)), then dy/dx = f’(g(x)) · g’(x). Deep networks are just long compositions of functions, which is exactly why the Chain Rule is the mathematical backbone of training them. For example, with f(x) = x² and g(x) = x + 1, at x = 2: g(2) = 3, f’(g(2)) = 2·3 = 6, g’(x) = 1, so dy/dx = 6 · 1 = 6.',
    template: {
      template_id: 'text_mcq',
      config: {
        question_id: 'cr-mcq-1',
        text: 'If y = f(g(x)), the Chain Rule says dy/dx equals...',
        options: ["f'(g(x)) · g'(x)", "f'(x) + g'(x)", "f(x) · g'(x)", "g'(f(x))"],
        correct_index: 0,
        misconception_by_index: {
          1: 'You confused the Chain Rule with the Sum Rule. Composed functions multiply derivatives, they don’t add them.',
          2: 'You confused this with the Product Rule, which applies to f(x)·g(x), not a composition f(g(x)).',
          3: 'Close, but the outer derivative must be evaluated at g(x), not x, and the inner derivative g’(x) is missing.',
        },
      },
    },
  },
};

// The backend's real curriculum (backend/app/services/curriculum.py) uses
// underscore node ids (gradient_descent, chain_rule); this file was built
// standalone with hyphenated ids. If a live backend session (real node ids)
// falls back mid-demo — e.g. the SKILLS.md §5 "pull Wi-Fi" resilience test
// triggered after onboarding already succeeded — a bare hyphenated lookup
// would miss. Alias both spellings to the same content so the fallback
// degrades correctly regardless of which session produced the node id.
FALLBACK_LESSONS['gradient_descent'] = FALLBACK_LESSONS['gradient-descent'];
FALLBACK_LESSONS['chain_rule'] = FALLBACK_LESSONS['chain-rule'];

// --- 4. Generic backup interactive-slider config (SKILLS.md §5) -------------
// Used whenever the adaptive-pivot call fails to generate a bespoke config —
// the UI still shows *an* interactive element rather than falling back to text.

export const FALLBACK_SLIDER_TEMPLATE: TemplateConfig = {
  template_id: 'interactive_slider',
  config: {
    label: 'Learning Rate',
    caption: 'Drag to see the effect on the loss curve.',
    min: 0,
    max: 10,
    step: 1,
    unit: '× 0.01',
    optimal_min: 3,
    optimal_max: 6,
    default_value: 8,
  },
};

// --- 5. Fallback code-playground template (free-text off-script beat) -------

export const FALLBACK_CODE_PLAYGROUND_TEMPLATE: TemplateConfig = {
  template_id: 'code_playground',
  config: {
    language: 'python',
    caption: 'A learning rate that is too high can overshoot the minimum — try it below.',
    code: `import numpy as np

def gradient_descent(loss_grad, x0, lr, steps=20):
    x = x0
    trace = [x]
    for _ in range(steps):
        x = x - lr * loss_grad(x)
        trace.append(x)
    return trace

# Try lr = 0.01 (stable) vs lr = 1.5 (diverges!)
loss_grad = lambda x: 2 * x  # gradient of x^2
print(gradient_descent(loss_grad, x0=10.0, lr=1.5))
`,
  },
};

export const FALLBACK_FREETEXT_REPLY =
  'Great question. If the learning rate is too high, each update overshoots the minimum — the loss can oscillate wildly or even diverge (grow toward infinity) instead of settling down. I’ve flagged "Learning Rate" as a gap to reinforce and pulled up a runnable example below so you can see the divergence yourself.';

// --- 6. Onboarding completion fallback (path generation) --------------------

export const FALLBACK_RECOMMENDED_NODE_ID = 'gradient-descent';
export const FALLBACK_NEXT_NODE_AFTER_MASTERY = 'chain-rule';

export const FALLBACK_ONBOARDING_INITIAL_CONFIDENCE = 12;
export const FALLBACK_ONBOARDING_FINAL_CONFIDENCE = 34;
export const FALLBACK_POST_MASTERY_CONFIDENCE = 41;

/** Preset TopicSelect labels that keep the SKILLS.md ML demo graph. */
export const DEMO_LEARNING_GOALS = [
  'Neural Network Fundamentals',
  'How models actually learn (gradient descent, backprop)',
  'Optimizers & regularization',
  'Not sure — diagnose me',
];

export function isDemoLearningGoal(goal: string | null | undefined): boolean {
  if (!goal || !goal.trim()) return true;
  return DEMO_LEARNING_GOALS.some((d) => d.toLowerCase() === goal.trim().toLowerCase());
}

function slugifyTopic(text: string): string {
  const slug = text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_|_$/g, '')
    .slice(0, 40);
  return slug || 'topic';
}

/** Deterministic topic-scoped graph used when the live backend is unreachable. */
export function topicFallbackGraph(
  learningGoal: string,
  phase: 'wake' | 'full',
): { nodes: Node[]; edges: Edge[]; recommendedId: string } {
  const topic = learningGoal.trim() || 'this topic';
  const slug = slugifyTopic(topic);
  const specs: { id: string; label: string }[] = [
    { id: `${slug}_foundations`, label: `${topic}: Foundations` },
    { id: `${slug}_vocabulary`, label: `${topic}: Key Vocabulary` },
    { id: `${slug}_core`, label: `${topic}: Core Concepts` },
    { id: `${slug}_mechanics`, label: `${topic}: How It Works` },
    { id: `${slug}_practice`, label: `${topic}: Worked Examples` },
    { id: `${slug}_pitfalls`, label: `${topic}: Common Pitfalls` },
    { id: `${slug}_techniques`, label: `${topic}: Techniques` },
    { id: `${slug}_mastery`, label: `${topic}: Fluency` },
  ];
  const edges: Edge[] = [
    { source: specs[0].id, target: specs[1].id },
    { source: specs[0].id, target: specs[2].id },
    { source: specs[1].id, target: specs[2].id },
    { source: specs[2].id, target: specs[3].id },
    { source: specs[3].id, target: specs[4].id },
    { source: specs[3].id, target: specs[5].id },
    { source: specs[4].id, target: specs[6].id },
    { source: specs[5].id, target: specs[6].id },
    { source: specs[6].id, target: specs[7].id },
  ];
  const gapIds = new Set([specs[2].id, specs[3].id]);
  const wakeIds = new Set([specs[2].id, specs[3].id, specs[0].id, specs[4].id, specs[5].id]);
  const recommendedId = specs[2].id;

  if (phase === 'wake') {
    const nodes: Node[] = specs
      .filter((n) => wakeIds.has(n.id))
      .map((n) => ({
        id: n.id,
        label: n.label,
        status: gapIds.has(n.id) ? 'gap' : 'locked',
      }));
    const visible = new Set(nodes.map((n) => n.id));
    return {
      nodes,
      edges: edges.filter((e) => visible.has(e.source) && visible.has(e.target)),
      recommendedId,
    };
  }

  const nodes: Node[] = specs.map((n) => ({
    id: n.id,
    label: n.label,
    status: n.id === recommendedId ? 'recommended' : gapIds.has(n.id) ? 'gap' : 'locked',
  }));
  return { nodes, edges, recommendedId };
}
