"""Standalone smoke test for LangGraphTutorEngine — exercises every
Protocol method against the real Groq API (no FastAPI server needed).

Run from anywhere:
    python backend/scripts/test_engine.py
or:
    cd backend && python scripts/test_engine.py

Prints timing for each call so wrong-answer-path latency (2 sequential LLM
calls: grade + pivot) can be sanity-checked against Agent 1's outer 4.0s
asyncio.wait_for budget.
"""
from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

# Make `app` importable regardless of cwd (this script lives in
# backend/scripts/, `app` package lives in backend/app/).
_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.services.langgraph_engine import LangGraphTutorEngine  # noqa: E402


def _hr(title: str) -> None:
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


async def timed(label: str, coro):
    start = time.monotonic()
    try:
        result = await coro
    except Exception as exc:  # pragma: no cover - manual smoke test
        elapsed = time.monotonic() - start
        print(f"[{label}] FAILED after {elapsed:.2f}s: {exc!r}")
        raise
    elapsed = time.monotonic() - start
    print(f"[{label}] {elapsed:.2f}s")
    print(result)
    return result, elapsed


async def main() -> None:
    engine = LangGraphTutorEngine()

    _hr("1) Onboarding — step 1 (no graph yet)")
    await timed(
        "onboarding step1",
        engine.grade_onboarding_answer(
            question_id="q1",
            selected_option="Minimizing a loss function over the training data",
            step=1,
            history=[],
        ),
    )

    _hr("2) Onboarding — step 2 (Graph Wake-Up: 2 gap + 3 locked nodes)")
    await timed(
        "onboarding step2",
        engine.grade_onboarding_answer(
            question_id="q2",
            selected_option="Decides how model weights are updated given the gradients",
            step=2,
            history=[{"q": "q1", "correct": True}],
        ),
    )

    _hr("3) Onboarding — step 5 (path planning, LLM call, full graph)")
    onboarding_final, t_path = await timed(
        "onboarding step5 (path_plan LLM call)",
        engine.grade_onboarding_answer(
            question_id="q5",
            selected_option="Overfitting memorizes training data but generalizes poorly; underfitting fails to learn the training data itself",
            step=5,
            history=[
                {"q": "q1", "correct": True},
                {"q": "q2", "correct": True},
                {"q": "q3", "correct": False},
                {"q": "q4", "correct": True},
            ],
        ),
    )
    recommended_node_id = onboarding_final.recommended_next_node_id or "optimizer"

    _hr(f"4) start_lesson('{recommended_node_id}') — explainer_llm, generates MCQ")
    lesson, t_lesson = await timed(
        "start_lesson",
        engine.start_lesson(recommended_node_id),
    )
    question_id = lesson.template.config["question_id"]
    options = lesson.template.config["options"]
    print(f"question_id={question_id!r}")
    print(f"options={options}")

    _hr("5) grade_lesson_answer — WRONG answer path (grader_llm + explainer_llm)")
    # Deliberately pick an option that is unlikely to be the correct one so
    # we exercise the 2-call wrong-answer path (grade -> pivot).
    wrong_option = options[-1]
    wrong_result, t_wrong = await timed(
        "grade_lesson_answer (wrong)",
        engine.grade_lesson_answer(
            node_id=recommended_node_id,
            question_id=question_id,
            selected_option=wrong_option,
        ),
    )
    print(f"combined wrong-answer-path latency: {t_wrong:.2f}s (budget: ~3.5s under Agent 1's 4.0s wrapper)")

    _hr(f"6) start_lesson('{recommended_node_id}') again — fresh MCQ for retry")
    lesson2, _ = await timed("start_lesson (retry)", engine.start_lesson(recommended_node_id))
    question_id2 = lesson2.template.config["question_id"]
    print(f"retry options={lesson2.template.config['options']}")

    _hr("7) grade_lesson_answer — CORRECT answer path (grader_llm only, no pivot call)")
    # Read the correct option straight from the engine's cache (test-only
    # introspection, not part of the Protocol surface) so this call
    # exercises the correct-answer branch deterministically.
    cached = engine._lesson_cache[(recommended_node_id, question_id2)]
    correct_option = cached.mcq_options[cached.correct_index]
    correct_result, t_correct = await timed(
        "grade_lesson_answer (correct)",
        engine.grade_lesson_answer(
            node_id=recommended_node_id,
            question_id=question_id2,
            selected_option=correct_option,
        ),
    )

    _hr("8) handle_freetext — off-script judge question")
    await timed(
        "handle_freetext",
        engine.handle_freetext(
            node_id=recommended_node_id,
            message="What happens if my learning rate is too high?",
            history=[],
        ),
    )

    _hr("Timing summary")
    print(f"start_lesson (1 LLM call):          {t_lesson:.2f}s")
    print(f"wrong-answer path (2 LLM calls):     {t_wrong:.2f}s")
    print(f"correct-answer path (1 LLM call):    {t_correct:.2f}s")
    print(f"onboarding path-plan (1 LLM call):   {t_path:.2f}s")


if __name__ == "__main__":
    asyncio.run(main())
