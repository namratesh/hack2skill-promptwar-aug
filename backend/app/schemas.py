"""
Phase 0 frozen contract (see AGENTS_PLAN.md). Mirrored by hand into
frontend/src/types/api.ts. Both files must stay in sync — changing shapes
here requires a broadcast to all other build tracks.
"""
from typing import Literal, Optional

from pydantic import BaseModel

# --- Node / Graph -----------------------------------------------------------

NodeStatus = Literal["locked", "gap", "in_progress", "mastered", "recommended"]


class Node(BaseModel):
    id: str
    label: str
    status: NodeStatus


class Edge(BaseModel):
    source: str
    target: str


# --- Onboarding --------------------------------------------------------------

class Question(BaseModel):
    id: str
    text: str
    options: list[str]
    difficulty: Literal["easy", "medium", "hard"]


# --- Templates -----------------------------------------------------------------

class TemplateConfig(BaseModel):
    template_id: Literal["text_mcq", "interactive_slider", "code_playground"]
    config: dict


# --- Node status update payload (shared shape) --------------------------------

class NodeStatusUpdate(BaseModel):
    id: str
    status: NodeStatus


# --- POST /api/onboarding/start -------------------------------------------

class OnboardingStartRequest(BaseModel):
    learning_goal: str


class OnboardingStartResponse(BaseModel):
    question: Question


# --- POST /api/onboarding/answer ----------------------------------------------

class OnboardingAnswerRequest(BaseModel):
    question_id: str
    selected_option: str
    step: int
    history: list
    learning_goal: Optional[str] = None


class OnboardingAnswerResponse(BaseModel):
    next_question: Optional[Question]
    nodes: list[Node]
    edges: list[Edge]
    confidence_score: float
    recommended_next_node_id: Optional[str]


# --- POST /api/lesson/start ----------------------------------------------------

class LessonStartRequest(BaseModel):
    node_id: str


class LessonStartResponse(BaseModel):
    explanation: str
    template: TemplateConfig


# --- POST /api/lesson/answer ---------------------------------------------------

class LessonAnswerRequest(BaseModel):
    node_id: str
    question_id: str
    selected_option: str


class LessonAnswerResponse(BaseModel):
    correct: bool
    misconception: Optional[str]
    template: Optional[TemplateConfig]
    node_status_update: Optional[NodeStatusUpdate]
    confidence_score: float
    recommended_next_node_id: Optional[str]


# --- POST /api/chat/freetext ----------------------------------------------------

class ChatFreetextRequest(BaseModel):
    node_id: Optional[str]
    message: str
    history: list


class ChatFreetextResponse(BaseModel):
    reply: str
    template: Optional[TemplateConfig]
    node_status_update: Optional[NodeStatusUpdate]


# --- GET /api/health -------------------------------------------------------------

class HealthResponse(BaseModel):
    status: Literal["ok"]
