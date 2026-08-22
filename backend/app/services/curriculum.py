"""
Static curriculum data: the 10-node prerequisite knowledge graph, the
5-question onboarding bank with Q3-Q5 adaptive branching, and canned lesson
content used by StubTutorEngine. This is deterministic lookup data, not an
LLM call, per AGENTS_PLAN.md Agent 1 scope.

Node ids / labels here are the canonical vocabulary shared with Agent 2
(LangGraph engine, when it needs to reference nodes) and Agent 3 (frontend
React Flow graph + fallbackContent.ts) — do not rename without a broadcast.
"""
from app.schemas import Edge, Node, NodeStatus, NodeStatusUpdate, Question, TemplateConfig

# ---------------------------------------------------------------------------
# 1. The 10-node prerequisite knowledge graph
# ---------------------------------------------------------------------------

NODE_LABELS: dict[str, str] = {
    "linear_algebra": "Linear Algebra Basics",
    "calculus_derivatives": "Derivatives & Calculus",
    "loss_functions": "Loss Functions",
    "neural_network_basics": "Neural Network Basics",
    "chain_rule": "Chain Rule",
    "gradient_descent": "Gradient Descent",
    "backpropagation": "Backpropagation",
    "learning_rate": "Learning Rate",
    "optimizers": "Optimizers",
    "overfitting_regularization": "Overfitting & Regularization",
}

# source = prerequisite, target = dependent node
PREREQ_EDGES: list[tuple[str, str]] = [
    ("linear_algebra", "neural_network_basics"),
    ("calculus_derivatives", "chain_rule"),
    ("loss_functions", "gradient_descent"),
    ("chain_rule", "gradient_descent"),
    ("neural_network_basics", "backpropagation"),
    ("chain_rule", "backpropagation"),
    ("gradient_descent", "learning_rate"),
    ("gradient_descent", "optimizers"),
    ("backpropagation", "optimizers"),
    ("optimizers", "overfitting_regularization"),
]

ALL_NODE_IDS: list[str] = list(NODE_LABELS.keys())

ALL_EDGES: list[Edge] = [Edge(source=s, target=t) for s, t in PREREQ_EDGES]

# The 5 nodes revealed at the "Graph Wake-Up" beat (SKILLS.md §4 step 3),
# right after Q2: 2 gap (red) + 3 locked (grey).
INITIAL_GAP_NODE_IDS: list[str] = ["gradient_descent", "chain_rule"]
INITIAL_LOCKED_NODE_IDS: list[str] = ["loss_functions", "backpropagation", "optimizers"]
INITIAL_VISIBLE_NODE_IDS: list[str] = INITIAL_GAP_NODE_IDS + INITIAL_LOCKED_NODE_IDS

# The node the path-plan (post Q5) recommends first — matches the demo's
# lesson-on-gradient_descent -> misconception -> slider -> mastered -> next
# recommended = chain_rule sequence (SKILLS.md §4 Phase 2-3).
FIRST_RECOMMENDED_NODE_ID = "gradient_descent"
SECOND_RECOMMENDED_NODE_ID = "chain_rule"


def _node(node_id: str, status: NodeStatus) -> Node:
    return Node(id=node_id, label=NODE_LABELS[node_id], status=status)


def build_initial_nodes() -> list[Node]:
    """5 nodes shown right after Q2: 2 gap (red) + 3 locked (grey)."""
    nodes = [_node(nid, "gap") for nid in INITIAL_GAP_NODE_IDS]
    nodes += [_node(nid, "locked") for nid in INITIAL_LOCKED_NODE_IDS]
    return nodes


def build_initial_edges() -> list[Edge]:
    visible = set(INITIAL_VISIBLE_NODE_IDS)
    return [e for e in ALL_EDGES if e.source in visible and e.target in visible]


def build_full_nodes(recommended_node_id: str | None = FIRST_RECOMMENDED_NODE_ID) -> list[Node]:
    """All 10 nodes, returned once Q5 completes and the path is generated.
    Everything not otherwise specified starts 'locked'; the two initial gap
    nodes stay 'gap' except the one flagged as recommended, which flips to
    'recommended' (the "first node turns Blue" beat)."""
    nodes: list[Node] = []
    for nid in ALL_NODE_IDS:
        if nid == recommended_node_id:
            status: NodeStatus = "recommended"
        elif nid in INITIAL_GAP_NODE_IDS:
            status = "gap"
        else:
            status = "locked"
        nodes.append(_node(nid, status))
    return nodes


# ---------------------------------------------------------------------------
# 2. Onboarding question bank (5-question flow, Q3-Q5 adaptive branching)
# ---------------------------------------------------------------------------

QUESTIONS: dict[str, Question] = {
    "q1": Question(
        id="q1",
        text="What is the primary purpose of a loss function in machine learning?",
        options=[
            "To measure how far the model's predictions are from the true values",
            "To store the model's trained weights on disk",
            "To visualize the training data distribution",
            "To compile the model into machine code",
        ],
        difficulty="easy",
    ),
    "q2": Question(
        id="q2",
        text="During gradient descent, what determines the size of each weight update step?",
        options=[
            "The learning rate multiplied by the gradient",
            "The total number of training examples",
            "The number of layers in the network",
            "The random seed used to initialize weights",
        ],
        difficulty="easy",
    ),
    "q3_easy": Question(
        id="q3_easy",
        text="In the expression y = f(g(x)), which rule tells you how to differentiate y with respect to x?",
        options=[
            "The chain rule",
            "The product rule",
            "The power rule",
            "L'Hopital's rule",
        ],
        difficulty="easy",
    ),
    "q3_hard": Question(
        id="q3_hard",
        text="When backpropagating through two stacked layers, why is the chain rule necessary rather than differentiating the loss directly with respect to the first layer's weights?",
        options=[
            "Because the loss depends on the first layer's weights only indirectly, through every downstream layer's output",
            "Because the first layer always has more parameters than later layers",
            "Because activation functions are not differentiable",
            "Because gradients only exist for the final layer",
        ],
        difficulty="hard",
    ),
    "q4_easy": Question(
        id="q4_easy",
        text="What does 'backpropagation' compute as it moves backward through a network?",
        options=[
            "The gradient of the loss with respect to each layer's weights",
            "The forward activations of each neuron",
            "The final prediction of the model",
            "The learning rate schedule",
        ],
        difficulty="easy",
    ),
    "q4_hard": Question(
        id="q4_hard",
        text="An optimizer like Adam adapts the effective step size per-parameter. What core information does it use to do this that plain SGD ignores?",
        options=[
            "Running estimates of each parameter's gradient magnitude/variance over time",
            "The total size of the training dataset",
            "The number of GPU cores available",
            "The batch normalization statistics only",
        ],
        difficulty="hard",
    ),
    "q5_easy": Question(
        id="q5_easy",
        text="If your model performs great on training data but poorly on new data, what problem are you most likely facing?",
        options=[
            "Overfitting",
            "Underfitting",
            "A learning rate that is too small",
            "Too few training epochs",
        ],
        difficulty="medium",
    ),
    "q5_hard": Question(
        id="q5_hard",
        text="Which regularization approach directly penalizes large weight magnitudes by adding a term to the loss function?",
        options=[
            "L2 (weight decay) regularization",
            "Dropout",
            "Early stopping",
            "Data augmentation",
        ],
        difficulty="hard",
    ),
}

CORRECT_OPTIONS: dict[str, str] = {
    "q1": QUESTIONS["q1"].options[0],
    "q2": QUESTIONS["q2"].options[0],
    "q3_easy": QUESTIONS["q3_easy"].options[0],
    "q3_hard": QUESTIONS["q3_hard"].options[0],
    "q4_easy": QUESTIONS["q4_easy"].options[0],
    "q4_hard": QUESTIONS["q4_hard"].options[0],
    "q5_easy": QUESTIONS["q5_easy"].options[0],
    "q5_hard": QUESTIONS["q5_hard"].options[0],
}

# Adaptive branching table: given the step just answered (1-4) and whether
# that answer was correct, which question comes next. Correct -> escalate
# difficulty; incorrect -> stay easier and re-probe (SKILLS.md §4 step 4).
NEXT_QUESTION_TABLE: dict[tuple[int, bool], str] = {
    (1, True): "q2",
    (1, False): "q2",  # Q1/Q2 are fixed intro questions regardless of correctness.
    (2, True): "q3_hard",
    (2, False): "q3_easy",
    (3, True): "q4_hard",
    (3, False): "q4_easy",
    (4, True): "q5_hard",
    (4, False): "q5_easy",
}

# Confidence score shown to the learner at each onboarding step. Lands on
# 34.0 after step 5 to match SKILLS.md §4 step 10's "34% -> 41%" beat once
# the first lesson (gradient_descent) is mastered.
CONFIDENCE_BY_STEP: dict[int, float] = {
    1: 10.0,
    2: 18.0,
    3: 24.0,
    4: 29.0,
    5: 34.0,
}

TOTAL_ONBOARDING_STEPS = 5


def is_answer_correct(question_id: str, selected_option: str) -> bool:
    correct = CORRECT_OPTIONS.get(question_id)
    return correct is not None and selected_option.strip() == correct


def next_onboarding_question(step: int, correct: bool) -> Question | None:
    """`step` is the step number of the question just answered (1-indexed).
    Returns None once onboarding is complete (after step 5)."""
    if step >= TOTAL_ONBOARDING_STEPS:
        return None
    next_id = NEXT_QUESTION_TABLE.get((step, correct))
    if next_id is None:
        return None
    return QUESTIONS[next_id]


# ---------------------------------------------------------------------------
# 3. Canned lesson content
# ---------------------------------------------------------------------------


class LessonContent:
    """Canned lesson content for one node: explanation + MCQ + misconception
    text + the interactive_slider pivot config shown after a wrong answer."""

    def __init__(
        self,
        node_id: str,
        explanation: str,
        question_id: str,
        options: list[str],
        correct_option: str,
        misconception: str,
        pivot_template: TemplateConfig,
        next_node_id: str | None,
    ):
        self.node_id = node_id
        self.explanation = explanation
        self.question_id = question_id
        self.options = options
        self.correct_option = correct_option
        self.misconception = misconception
        self.pivot_template = pivot_template
        self.next_node_id = next_node_id

    def mcq_template(self) -> TemplateConfig:
        return TemplateConfig(
            template_id="text_mcq",
            config={
                "question_id": self.question_id,
                "text": "Based on the explanation above, which of these is correct?",
                "options": self.options,
            },
        )


LESSONS: dict[str, LessonContent] = {
    "gradient_descent": LessonContent(
        node_id="gradient_descent",
        explanation=(
            "Gradient Descent is an iterative optimization algorithm used to "
            "minimize a model's loss function. At each step, it computes the "
            "gradient (the direction of steepest increase) of the loss with "
            "respect to the weights, then updates the weights in the "
            "*opposite* direction, scaled by the learning rate. Picture "
            "walking downhill in thick fog: you can't see the valley, but "
            "you can feel the slope under your feet, so you take a step "
            "proportional to that slope — e.g. a gradient of 4 with a "
            "learning rate of 0.1 moves the weight by 0.4, and the step "
            "shrinks automatically as the slope flattens near the minimum."
        ),
        question_id="gradient_descent_mcq1",
        options=[
            "It updates weights by subtracting the gradient of the loss, scaled by the learning rate",
            "It replaces the model's learning rule with an adaptive optimizer schedule",
            "It randomly perturbs weights until the loss happens to decrease",
            "It only updates the final layer's weights, ignoring earlier layers",
        ],
        correct_option="It updates weights by subtracting the gradient of the loss, scaled by the learning rate",
        misconception=(
            "You're confusing the Optimizer with the core Learning Rule. Gradient "
            "descent *itself* is the underlying rule — subtract the gradient, scaled "
            "by the learning rate. An optimizer (like Adam or SGD-with-momentum) is "
            "a strategy for *how* that update is applied; it doesn't replace the rule."
        ),
        pivot_template=TemplateConfig(
            template_id="interactive_slider",
            config={
                "min": 0,
                "max": 10,
                "step": 1,
                "label": "Learning Rate (x0.01)",
                "caption": "Drag to see the effect on the loss curve.",
                "correct_option": "It updates weights by subtracting the gradient of the loss, scaled by the learning rate",
            },
        ),
        next_node_id="chain_rule",
    ),
    "chain_rule": LessonContent(
        node_id="chain_rule",
        explanation=(
            "The Chain Rule lets you differentiate a composition of functions: "
            "if y = f(g(x)), then dy/dx = f'(g(x)) * g'(x). In neural networks, "
            "this is exactly how backpropagation computes how a change deep in "
            "the network affects the final loss — by multiplying local "
            "derivatives layer by layer, back to front. For example, with "
            "f(u) = u^2 and g(x) = x + 1, at x = 2 we get g(2) = 3, "
            "f'(g(2)) = 2*3 = 6, g'(x) = 1, so dy/dx = 6 * 1 = 6 — the same "
            "layer-by-layer multiplication backprop performs at every weight."
        ),
        question_id="chain_rule_mcq1",
        options=[
            "Multiply the local derivatives along the path from the loss back to the weight",
            "Add the derivatives of every layer together",
            "Only differentiate the very last layer's activation",
            "Average the gradients across the entire dataset first",
        ],
        correct_option="Multiply the local derivatives along the path from the loss back to the weight",
        misconception=(
            "You're confusing the Chain Rule's multiplicative composition with simple "
            "gradient averaging. Backprop doesn't sum or average local derivatives — it "
            "multiplies them along the path from the loss back to each weight, which is "
            "exactly why vanishing/exploding gradients happen in deep networks."
        ),
        pivot_template=TemplateConfig(
            template_id="interactive_slider",
            config={
                "min": 0,
                "max": 10,
                "step": 1,
                "label": "Network Depth (# layers)",
                "caption": "Drag to see how gradient magnitude compounds through layers.",
                "correct_option": "Multiply the local derivatives along the path from the loss back to the weight",
            },
        ),
        next_node_id="backpropagation",
    ),
}

_GENERIC_OPTIONS = [
    "It directly affects how the model learns from data",
    "It has no effect on model training",
    "It only matters during data preprocessing",
    "It is unrelated to the loss function",
]


def get_lesson(node_id: str) -> LessonContent:
    """Returns handcrafted content for known nodes, else a generic-but-valid
    canned lesson so any of the 10 node ids is demoable, not just the two
    scripted ones."""
    if node_id in LESSONS:
        return LESSONS[node_id]
    label = NODE_LABELS.get(node_id, node_id)
    correct = _GENERIC_OPTIONS[0]
    return LessonContent(
        node_id=node_id,
        explanation=(
            f"{label} is a core building block on your learning path. "
            f"For example, imagine two models trained on the same data that "
            f"differ only in how they handle {label.lower()} — comparing "
            f"their behavior side by side is exactly how you'd notice the "
            f"concrete effect {label} has on training. "
            f"Let's check your understanding with a quick question."
        ),
        question_id=f"{node_id}_mcq1",
        options=_GENERIC_OPTIONS,
        correct_option=correct,
        misconception=(
            f"That's a common mix-up with {label} — it's easy to conflate the "
            f"mechanism with its effect. Let's slow down and visualize it instead."
        ),
        pivot_template=TemplateConfig(
            template_id="interactive_slider",
            config={
                "min": 0,
                "max": 10,
                "step": 1,
                "label": f"Adjust {label}",
                "caption": "Drag to see the effect.",
                "correct_option": correct,
            },
        ),
        next_node_id=None,
    )


def recommended_after(node_id: str) -> str | None:
    lesson = LESSONS.get(node_id)
    if lesson is not None:
        return lesson.next_node_id
    # Fall back to the first not-yet-recommended node in curriculum order.
    for nid in ALL_NODE_IDS:
        if nid != node_id:
            return nid
    return None
