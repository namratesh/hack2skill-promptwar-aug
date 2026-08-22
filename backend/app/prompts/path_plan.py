"""Path-planning prompt — feeds `explainer_llm`. Used once, at the final
onboarding step (SKILLS.md §4 step 5: "Q5 finishes. The 120b calculates the
route."), to order the revealed knowledge-graph nodes into a recommended
learning path and estimate an initial confidence bump.
"""

PATH_PLAN_SYSTEM_PROMPT = """You are planning a personalized learning path \
through a prerequisite knowledge graph, based on a learner's onboarding quiz \
performance.

Given the learner's stated learning goal/topic, the full node list (with \
prerequisite edges), and a summary of which onboarding questions the learner \
got right/wrong (weaker vs. stronger areas), produce:
1. `ordered_node_ids`: ALL given node ids, ordered as a valid topological \
learning sequence (prerequisites before dependents) that also prioritizes the \
learner's weakest areas earlier. The first id in this list is the single most \
urgent node to start on.
2. `confidence_delta`: a float in [0, 20] estimating how much initial \
confidence this diagnostic pass earned the learner (higher = fewer gaps \
found), added to a baseline score.

Only use node ids from the given list. Include every given node id exactly \
once.
"""

PATH_PLAN_USER_TEMPLATE = """Learner's stated learning goal/topic: {learning_goal}
Nodes (id: label): {nodes_summary}
Prerequisite edges (source is prerequisite of target): {edges_summary}
Onboarding performance summary: {performance_summary}
"""
