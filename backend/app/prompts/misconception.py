"""Misconception-extraction style guide.

This is intentionally kept separate from `grading.py` so the *phrasing rules*
for the misconception banner text (a judge-visible UI element, see SKILLS.md
§4 step 8 UI Mutation A) can be iterated on independently of the raw
correct/incorrect grading logic. At runtime the grading chain composes this
into the single `grader_llm` call (see `grading.py` docstring for why this
isn't a second call).
"""

MISCONCEPTION_STYLE_GUIDE = """Misconception phrasing rules (this text is shown \
directly to the learner in a sticky UI banner, so it must read as a crisp, \
specific diagnosis, not generic feedback):
- Name BOTH concepts the learner is conflating, e.g. "You're confusing the \
Optimizer with the Learning Rule."
- Keep it under 20 words, one sentence, no hedging ("might", "perhaps").
- Never say just "incorrect" or "wrong answer" — always name the specific gap.
- Ground it in the actual distractor the learner picked, not a generic guess.

Examples:
- "You're confusing the Optimizer with the Learning Rule — the optimizer \
decides *how* weights update, not *by how much*."
- "You mixed up the Chain Rule with simple differentiation — backprop needs \
the chain rule to propagate error through layers."
"""
