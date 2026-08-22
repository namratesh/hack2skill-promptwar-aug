# Project "Aether" – Adaptive Learning Intelligence
### Final Build Specification for Google PromptWars (React/TS frontend + Python FastAPI backend + Groq `https://api.groq.com/openai/v1`)

---

### 1. The Elevator Pitch (For Your Opening Statement)
> *"Aether is an AI tutor that doesn't just grade answers—it maps your brain. It detects the exact misconception, pivots its teaching style to a visual simulation, and visibly evolves your knowledge graph in real-time. We prove adaptation, not just generation."*

---

### 2. Tech Stack (The Exact Tools)
| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React 18 + TypeScript + Vite | Fast UI rendering. |
| **UI Components** | Tailwind CSS + Shadcn/ui | Pre-styled cards, buttons, toasts (speeds up building). |
| **State Management** | Zustand + `localStorage` | Single source of truth for Learner JSON; persists on refresh. |
| **Graph Visualization** | React Flow (or Vis.js) | Interactive knowledge map (Red/Yellow/Green nodes). |
| **Backend** | Python FastAPI (`/api/chat`) | Proxies Groq API key (keeps secrets safe). CORS enabled for the Vite dev origin. |
| **AI Models** | `openai/gpt-oss-20b` (Grader) & `openai/gpt-oss-120b` (Explainer/Router) | Fast checks + Deep reasoning. |
| **Backup/Resilience** | Hardcoded `fallbackContent.ts` | 3 pre-written explanations + 1 backup slider config. |

---

### 3. Core Functional Specifications (Must-Have)
*Check these off during your build to ensure functional evaluation passes:*

- [ ] **Onboarding Wizard (5 Questions):** Graph updates live *after Question #2*, proving real-time diagnosis.
- [ ] **Dynamic Knowledge Graph:** Nodes colored **Red** (Gap), **Yellow** (In Progress), **Green** (Mastered), **Blue** (Recommended Next).
- [ ] **Dual-Model Routing:** `20b` handles MCQ grading & misconception extraction (< 1 sec). `120b` handles explanation generation, interactive template selection, and path routing.
- [ ] **Misconception Interceptor:** Sticky banner that explicitly states *why* the user is wrong (e.g., "You confused Gradient Descent with Backprop").
- [ ] **Adaptive UI Pivot:** System outputs `template_id: "slider"` -> React renders a pre-built Interactive Slider instead of text.
- [ ] **Celebration + Next Step:** After a correct answer, a toast + a persistent card shows the next recommended Node with a "Continue" button.
- [ ] **Confidence Animation:** The global score visually flips/animates upward when a node turns Green.
- [ ] **Free-Text Fallback:** User can type any question; system still updates the knowledge graph and can trigger interactive components.

---

### 4. Detailed UI Workflow (The Judge's 3-Minute Journey)
*This is the exact sequence they will evaluate. Every arrow (`->`) represents a visible UI mutation.*

#### Phase 1: Onboarding (Seconds 0–45)
1. **Landing Screen:** Split view. Left = 5-step Wizard. Right = Empty React Flow canvas.
2. **User answers Q1 & Q2** (Easy/Medium).
3. **Graph Wake-Up:** After Q2, the React Flow instantly populates with **2 Red nodes** and **3 Grey nodes**.
4. **User answers Q3–Q5** (Adaptive difficulty based on previous answers).
5. **Path Generation:** Q5 finishes. The `120b` calculates the route. The UI draws a **glowing Blue dotted line** connecting the nodes. The first node turns **Blue** (Recommended). A "Start Learning" button appears.

#### Phase 2: The Core Adaptive Loop (Seconds 45–120)
6. **User clicks the Blue node.** Left panel switches to Chat/Lesson view. Skeleton loader appears (masking 120b latency).
7. **Lesson Renders:** The 120b returns an explanation + a 4-option MCQ.
8. **User picks the *wrong* distractor.**
   - **UI Mutation A:** The 20b flags the error. A **Sticky Red/Orange Banner** pins to the top of the chat: *"Detected Misconception: Confusing Optimizer with Learning Rule."* (It stays prominent for 5 seconds, then minimizes).
   - **UI Mutation B:** The node on the graph shakes and turns **Deep Red**.
9. **The Adaptive Pivot:** The 120b detects the gap and outputs `{ template_id: "interactive_slider", config: { min:0, max:10 } }`.
   - **UI Mutation C:** The MCQ disappears. Instantly replaced by a **React Slider** with a real-time loss curve chart. Caption: *"Drag to see the effect."*

#### Phase 3: Mastery & Transition (Seconds 120–150)
10. **User drags the slider and answers the retry correctly.**
    - **UI Mutation D (Celebration):** A green checkmark toast pops up. The node on the React Flow instantly flips to **Green**.
    - **UI Mutation E (Score):** The top navbar's "Confidence Score" animates via a number flip (**34% → 41%**).
    - **UI Mutation F (Next Step):** A persistent success card anchors below the chat: *"Concept Mastered! 🎉 Next recommended: Chain Rule"* with a large **"Continue →"** button.

#### Phase 4: Off-Script Judge Test (Seconds 150–180)
11. **Judge types a raw question:** *"What happens if my learning rate is too high?"*
    - The UI shows a typing indicator. The 120b processes this. It updates the background Knowledge State (Zustand). If it detects a new gap, it can still render a pre-built "Code Playground" template, proving the system adapts to *free text*, not just buttons.

---

### 5. The "Invisible" Resilience (Scoring Safety Nets)
*To ensure the demo doesn't die due to Wi-Fi or API rate limits:*

- **The 5-Second Rule:** If `gpt-oss-120b` takes > 4 seconds, the system auto-aborts the call and falls back to a **pre-written explanation** (stored locally in `fallbackContent.ts`).
- **The Backup Slider:** If the 120b fails to generate the interactive config, the UI defaults to a generic "Adjust X" slider so the judge still sees an interactive element.
- **Local Persistence:** Zustand saves the entire knowledge graph to `localStorage`. If the judge accidentally refreshes the browser, the graph reloads perfectly (proving state management).

---

### 6. Zustand State Schema (The Exact JSON)
*This is what your `learnerStore.ts` must look like to drive the UI:*

```typescript
interface LearnerStore {
  // Core Knowledge
  // 'locked' = the grey/not-yet-diagnosed nodes seen after Q2 in the onboarding flow (§4 step 3)
  nodes: { id: string; label: string; status: 'locked' | 'gap' | 'in_progress' | 'mastered' | 'recommended' }[];
  edges: { source: string; target: string }[];

  // Tracking
  confidenceScore: number;
  previousConfidenceScore: number; // Triggers animation

  // Misconception Interceptor
  activeMisconception: string | null;
  misconceptionTimestamp: number | null;

  // Celebrations
  lastMasteredNodeId: string | null;
  showCelebration: boolean;
  recommendedNextNodeId: string | null;

  // UI State
  isLoading: boolean;
  currentTemplate: 'text_mcq' | 'interactive_slider' | 'code_playground' | null;

  // Actions
  updateNodeStatus: (id: string, status: 'locked' | 'gap' | 'in_progress' | 'mastered' | 'recommended') => void;
  setMisconception: (text: string) => void;
  setConfidenceScore: (score: number) => void;
  setTemplate: (template: 'text_mcq' | 'interactive_slider' | 'code_playground') => void;
}
```

---

### 7. The 3-Hour Build Clock (Final Execution Plan)

| Time Block | Task | Who/How |
| :--- | :--- | :--- |
| **Hour 1** | **Foundation & Backups** | Set up FastAPI `/api/chat` route. Write the 3 fallback explanations in `backupContent.ts`. Implement the 5-second timeout logic. Hardcode the initial React Flow node map (10 prerequisite nodes). |
| **Hour 2** | **UI Generation (Claude Code)** | Prompt Claude: *"Build a React/TS app with a split view. Left: Onboarding wizard + chat. Right: React Flow. Use Zustand."* Copy-paste Claude's output. Hook up the API call. |
| **Hour 3** | **Polish & the "Polish" Features** | Wire the Misconception Banner (show for 5 seconds). Wire the Confidence Score animation (`react-countup`). Hardcode the Celebration card render. Test the fallback by intentionally disconnecting Wi-Fi. |

---

### 8. The Winning Judge Script (Your Verbal Pitch)
*Say this verbatim while clicking through the demo:*

> *"Most AI tutors just generate text. Aether builds a living map of your brain. Watch—I'll answer this MCQ wrong on purpose. [Clicks wrong.] Look at the banner: it doesn't say 'Incorrect.' It says I confused the optimizer with the learning rule. That's the misconception interceptor. Now, notice the UI doesn't give me another paragraph—it completely mutates into an interactive slider to fix that exact gap. [Drags slider, answers correctly.] Watch the node turn green, the confidence score animate up, and the system instantly serves the next recommended step. We're not just answering questions; we're dynamically restructuring knowledge in real-time."*

---

### 9. Judging Rubric (Score = Sum of All 6 Parameters — None Ignored)

| Impact | Parameter | What it measures |
| :--- | :--- | :--- |
| **High** | Problem Statement Alignment | Targets the core challenge, user needs & objectives |
| **High** | Code Quality | Clean, readable & well-structured code |
| **Medium** | Security | Safe practices, avoids common vulnerabilities |
| **Medium** | Efficiency | Optimal use of time & memory |
| **Low** | Testing | Easily testable & maintainable code |
| **Low** | Accessibility | Usable for diverse users & environments |

**Priority order while building/reviewing:**
1. Nail Problem Statement Alignment + Code Quality first (High Impact) — these move the leaderboard most.
2. Don't skip Security (protect the Groq API key server-side, validate `/api/chat` input, no secrets in frontend bundle) or Efficiency (avoid wasteful re-renders/re-fetches, sane model choice per call) — still Medium Impact.
3. Once the scripted demo (§4) works end-to-end, spend remaining time on Testing (a few meaningful tests) and Accessibility (semantic HTML, keyboard nav, sufficient color contrast on the graph's Red/Yellow/Green nodes) — Low Impact individually, but they're what separates close scores.

This doesn't override §5's resilience shortcuts (fallback content, timeouts) — it means the shortcuts themselves should stay clean and secure rather than sloppy, since Code Quality is scored High Impact, not treated as optional polish.
