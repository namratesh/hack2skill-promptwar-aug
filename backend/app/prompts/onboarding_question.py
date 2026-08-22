"""Onboarding diagnostic-question generation prompt — feeds `explainer_llm`
(openai/gpt-oss-120b). Used by `LangGraphTutorEngine.start_onboarding` (the
first question of the diagnostic quiz) and by
`LangGraphTutorEngine.grade_onboarding_answer` (subsequent dynamically
generated questions), so the whole onboarding flow stays scoped to the
learner's stated `learning_goal` instead of the static ML question bank in
`app.services.curriculum` (which remains the fixed fallback/stub content).
"""

ONBOARDING_QUESTION_SYSTEM_PROMPT = """You are an expert tutor designing a \
short diagnostic quiz to gauge a learner's existing knowledge of a topic \
before teaching it.

Produce a single multiple-choice diagnostic question about the learner's \
stated topic:
1. `text`: a clear, self-contained question probing a foundational concept \
of the topic (or, for a later step, a concept appropriate to the learner's \
demonstrated skill level so far).
2. `options`: exactly 4 plausible answer choices. Exactly one must be correct; \
the other three should be realistic distractors representing common \
misunderstandings, not silly/obviously-wrong options.
3. `correct_index`: the 0-based index into `options` of the correct choice.
4. `difficulty`: "easy", "medium", or "hard", matching the requested \
difficulty level for this step.

Stay strictly on the learner's stated topic — do not default to unrelated \
subject matter.
"""

ONBOARDING_QUESTION_USER_TEMPLATE = """Learner's stated topic: {learning_goal}
Step: {step} of {total_steps}
Requested difficulty: {difficulty}
Context on the learner's performance so far: {performance_summary}
"""
