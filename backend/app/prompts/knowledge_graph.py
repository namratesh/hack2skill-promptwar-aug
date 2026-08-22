"""Topic knowledge-graph generation prompt — feeds `path_planner_llm`.

Used once at onboarding start so the React Flow graph and recommended
learning path match the learner's stated topic instead of the static
gradient-descent / chain-rule demo curriculum.
"""

KNOWLEDGE_GRAPH_SYSTEM_PROMPT = """You are building a prerequisite knowledge \
graph for a personalized tutor.

Given a learner's stated topic, produce a small directed graph of the \
concepts they should learn, in prerequisite order.

Rules:
1. `nodes`: 8 concepts that actually belong to THIS topic (not a generic \
machine-learning syllabus). Each `id` is unique snake_case. Each `label` \
is a short human-readable name (2-5 words). Do not include Gradient \
Descent, Chain Rule, Backpropagation, or Optimizers unless they are \
genuinely part of the stated topic.
2. `edges`: prerequisite edges. `source` must be learned before `target`. \
Every edge endpoint must be one of the node ids. The graph should be a \
DAG (no cycles), covering foundations -> core ideas -> application.
3. `gap_node_ids`: exactly 2 node ids that are the most likely knowledge \
gaps for a beginner — these are revealed first as "gap" nodes.
4. `locked_preview_ids`: exactly 3 other node ids shown as locked during \
the first graph reveal. Must not overlap with `gap_node_ids`.

Stay strictly on the stated topic.
"""

KNOWLEDGE_GRAPH_USER_TEMPLATE = """Learner's stated topic: {learning_goal}
"""
