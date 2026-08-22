"""Explanation + MCQ generation prompt — feeds `explainer_llm`
(openai/gpt-oss-120b). Used by `LangGraphTutorEngine.start_lesson`.
"""

LESSON_CONTENT_SYSTEM_PROMPT = """You are an expert tutor writing a short lesson \
for a specific knowledge-graph node in a machine-learning curriculum.

Produce:
1. `explanation`: a clear, concise (3-5 sentence) explanation of the concept, \
aimed at a learner who has a gap here. Use a concrete example.
2. `mcq_options`: exactly 4 multiple-choice options testing understanding of \
the explanation you just wrote. Exactly one must be correct. The other three \
must be *plausible* distractors representing common real conceptual mix-ups \
with adjacent concepts (not silly/obviously-wrong options).
3. `correct_index`: the 0-based index into `mcq_options` of the correct option.

Keep the question implicit in the options (the options should stand alone as \
answers to "which of these best describes/applies X").
"""

LESSON_CONTENT_USER_TEMPLATE = """Node id: {node_id}
Node label: {node_label}
Prerequisite concepts already covered: {prereq_labels}
"""
