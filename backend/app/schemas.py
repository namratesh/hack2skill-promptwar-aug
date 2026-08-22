"""
Phase 0 frozen contract (see AGENTS_PLAN.md). Mirrored by hand into
frontend/src/types/api.ts. Both files must stay in sync — changing shapes
here requires a broadcast to all other build tracks.
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field

# --- Node / Graph -----------------------------------------------------------

NodeStatus = Literal["locked", "gap", "in_progress", "mastered", "recommended"]


class Node(BaseModel):
    """A single concept node in the learner's knowledge graph."""

    id: str = Field(..., min_length=1, max_length=80)
    label: str = Field(..., min_length=1, max_length=200)
    status: NodeStatus


class Edge(BaseModel):
    """A directed prerequisite edge between two knowledge-graph nodes."""

    source: str = Field(..., min_length=1, max_length=80)
    target: str = Field(..., min_length=1, max_length=80)


# --- Onboarding --------------------------------------------------------------

class Question(BaseModel):
    """An onboarding diagnostic question with multiple-choice options."""

    id: str = Field(..., min_length=1, max_length=80)
    text: str = Field(..., min_length=1, max_length=2000)
    options: list[str] = Field(..., min_length=2, max_length=6)
    difficulty: Literal["easy", "medium", "hard"]


# --- Templates -----------------------------------------------------------------

class TemplateConfig(BaseModel):
    """Polymorphic template payload whose ``config`` shape depends on ``template_id``."""

    template_id: Literal["text_mcq", "interactive_slider", "code_playground"]
    config: dict


# --- Node status update payload (shared shape) --------------------------------

class NodeStatusUpdate(BaseModel):
    """Lightweight payload to update a single node's status in the frontend store."""

    id: str = Field(..., min_length=1, max_length=80)
    status: NodeStatus


# --- Onboarding history entry (typed replacement for bare ``list``) -----------

class OnboardingHistoryEntry(BaseModel):
    """One entry in the onboarding answer history sent by the frontend."""

    q: str = Field(..., description="Question ID that was answered")
    correct: bool = Field(..., description="Whether the learner answered correctly")


# --- POST /api/onboarding/start -------------------------------------------

class OnboardingStartRequest(BaseModel):
    """Request body for starting an onboarding session with a learning goal."""

    learning_goal: str = Field(
        ..., min_length=1, max_length=500,
        description="The topic or subject the learner wants to study.",
    )


class OnboardingStartResponse(BaseModel):
    """Response containing the first onboarding diagnostic question."""

    question: Question


# --- POST /api/onboarding/answer ----------------------------------------------

class OnboardingAnswerRequest(BaseModel):
    """Request body for submitting an answer to an onboarding question."""

    question_id: str = Field(..., min_length=1, max_length=80)
    selected_option: str = Field(..., min_length=1, max_length=1000)
    step: int = Field(..., ge=1, le=10)
    history: list = Field(default_factory=list, max_length=20)
    learning_goal: Optional[str] = Field(
        default=None, max_length=500,
    )


class OnboardingAnswerResponse(BaseModel):
    """Response after grading an onboarding answer — may include the next
    question and/or a knowledge-graph update."""

    next_question: Optional[Question]
    nodes: list[Node]
    edges: list[Edge]
    confidence_score: float = Field(..., ge=0, le=100)
    recommended_next_node_id: Optional[str]


# --- POST /api/lesson/start ----------------------------------------------------

class LessonStartRequest(BaseModel):
    """Request body for starting a lesson on a specific knowledge-graph node."""

    node_id: str = Field(..., min_length=1, max_length=80)


class LessonStartResponse(BaseModel):
    """Response containing the lesson explanation and an interactive template."""

    explanation: str
    template: TemplateConfig


# --- POST /api/lesson/answer ---------------------------------------------------

class LessonAnswerRequest(BaseModel):
    """Request body for submitting an answer to a lesson question."""

    node_id: str = Field(..., min_length=1, max_length=80)
    question_id: str = Field(..., min_length=1, max_length=80)
    selected_option: str = Field(..., min_length=1, max_length=1000)


class LessonAnswerResponse(BaseModel):
    """Response after grading a lesson answer — includes misconception feedback
    on wrong answers and confidence/node-status updates."""

    correct: bool
    misconception: Optional[str]
    template: Optional[TemplateConfig]
    node_status_update: Optional[NodeStatusUpdate]
    confidence_score: float = Field(..., ge=0, le=100)
    recommended_next_node_id: Optional[str]


# --- POST /api/chat/freetext ----------------------------------------------------

class ChatFreetextRequest(BaseModel):
    """Request body for a free-text chat message from the learner."""

    node_id: Optional[str] = Field(default=None, max_length=80)
    message: str = Field(..., min_length=1, max_length=2000)
    history: list = Field(default_factory=list, max_length=50)


class ChatFreetextResponse(BaseModel):
    """Response to a free-text message — may include an interactive template
    and/or a node-status update if a knowledge gap is detected."""

    reply: str
    template: Optional[TemplateConfig]
    node_status_update: Optional[NodeStatusUpdate]


# --- GET /api/health -------------------------------------------------------------

class HealthResponse(BaseModel):
    """Simple liveness response for container healthchecks."""

    status: Literal["ok"]

