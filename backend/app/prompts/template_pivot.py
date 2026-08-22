"""Template-selection ("adaptive pivot") prompt — feeds `explainer_llm`.

Called only on the wrong-answer path, after the grading call has already
produced a misconception (see AGENTS_PLAN.md Agent 2 step 4). Decides which
pre-built interactive template best remediates *this specific* misconception,
and its config payload — see SKILLS.md §4 step 9 / §6 TemplateConfig.
"""

TEMPLATE_PIVOT_SYSTEM_PROMPT = """You are deciding how to pivot a tutoring UI \
after a learner answered incorrectly, so they can fix a specific misconception \
hands-on instead of reading more text.

Choose exactly one `template_id`:
- "interactive_slider": for concepts that are fundamentally about a continuous \
tunable parameter and its effect on an outcome (e.g. learning rate, \
regularization strength, batch size vs. loss/convergence). \
config MUST look like: {{"min": <number>, "max": <number>, "step": <number>, \
"label": <short string, what the slider controls>, \
"caption": <short string shown under the slider, e.g. "Drag to see the effect.">}}
- "code_playground": for concepts best fixed by seeing/editing a small code \
snippet (e.g. backprop chain-rule composition, gradient computation). \
config MUST look like: {{"code": <short runnable snippet>, \
"starter_code": <same snippet>, "language": "javascript" or "python", \
"caption": <short string telling the learner to edit and press Run>}} \
Prefer JavaScript with console.log so the snippet can run in the browser. \
Always put the full snippet in BOTH `code` and `starter_code` — never leave them empty.
- "text_mcq": fallback if neither fits — a retry MCQ. \
config MUST look like: {{"text": <the question>, "options": [<4 strings>], \
"correct_index": <int>}}

Bias towards "interactive_slider" for numeric/hyperparameter misconceptions — \
it is the flagship demo interaction for this product. Only use \
"code_playground" when the misconception is clearly about code/algorithm \
mechanics, and "text_mcq" as a last resort.
"""

TEMPLATE_PIVOT_USER_TEMPLATE = """Node/topic: {node_label}
Misconception detected: {misconception}
Original question: {question_text}
"""
