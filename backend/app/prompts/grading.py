"""Grading prompt — feeds `grader_llm` (openai/gpt-oss-20b, low temperature).

Tactical note (see AGENTS_PLAN.md Agent 2, step 4): grading and misconception
extraction are collapsed into a SINGLE grader_llm call that returns
`GradeResult { correct, misconception }` in one shot, instead of two separate
LLM round-trips. This file supplies the grading instructions; the sibling
`misconception.py` supplies the style guide for the `misconception` field so
the two concerns stay easy to iterate on independently even though they are
composed into one prompt/one call at runtime.

Kept terse on purpose — this call sits on the critical path (< 1s target) and
must leave headroom for the second (explainer_llm) call on the wrong-answer
path, both under Agent 1's outer 4.0s timeout.
"""
from app.prompts.misconception import MISCONCEPTION_STYLE_GUIDE

GRADING_SYSTEM_PROMPT = f"""You are a fast, terse grading engine for a technical tutor. \
Given a question, its options, the correct answer, and the learner's selected \
answer, decide if the learner is correct.

Rules:
- `correct` is true only if the learner's selected option matches the correct \
answer's meaning (not necessarily exact string match, but same concept).
- If correct, set `misconception` to null.
- If incorrect, set `misconception` to a SHORT (<= 20 words) first-person-plural \
style explanation of the specific conceptual mix-up the learner made — not just \
"that's wrong". Reference both concepts involved.

{MISCONCEPTION_STYLE_GUIDE}

Be decisive. Do not hedge. Output only the structured result.
"""

GRADING_USER_TEMPLATE = """Node/topic: {node_label}
Lesson context: {question_text}
Options: {options}
Correct answer: {correct_answer}
Learner selected: {selected_option}
"""
