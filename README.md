# AI-LMS-Advanced

A full-stack **AI-Integrated Learning Management System (LMS)** built with **React (Vite)**, **Python Flask**, **SQLite (SQLAlchemy)**, **Flask-JWT-Extended**, **python-pptx + Pillow**, and **Google Gemini API**.

Designed with backend-enforced **JWT authentication**, **Student & Teacher role-based access control (RBAC)**, structured **AI quiz generation & publishing**, **AI PowerPoint (`.pptx`) generation with visual diagrams and in-browser slide preview**, and a **multi-turn AI academic doubt-solving chatbot**.

---

## Key Features

### 1. Authentication & Role-Based Authorization
- **Secure Registration & Login** with Werkzeug `pbkdf2:sha256` password hashing (`POST /api/auth/register`, `POST /api/auth/login`).
- **JWT Access Tokens** carrying user identity and role claims with configurable expiration and `401 Unauthorized` session handling.
- **Server-Side Logout** using a SQLite `token_blocklist` table (`POST /api/auth/logout`).
- **Backend-Enforced RBAC** via `@role_required("teacher")` and `@role_required("student")` decorators returning `403 Forbidden` for unauthorized role access, plus resource ownership checks.
- **Protected React Routes** using `AuthContext` and `ProtectedRoute` with persistent login across page refreshes.

### 2. Teacher Workspace
- **Learning Materials Management**: Upload `.pdf`, `.txt`, and `.md` study materials (saved securely with UUID filenames), view/download, and delete own materials.
- **Educational Videos**: Add and manage topic-tagged YouTube/video links.
- **AI Quiz Generator**:
  - Generate **MCQs** (4 options) and **True/False** questions from a topic, pasted study notes, or an uploaded PDF/TXT/MD material using Google Gemini.
  - Configure question count (`1–20`) and difficulty (`easy`, `medium`, `hard`).
  - Strict JSON schema validation, duplicate filtering, and error handling.
  - Preview, inline edit, delete, or **regenerate individual questions** before saving.
  - Quizzes save as **Draft** first and require explicit **Publish** approval before students can attempt them.
- **AI Presentation (`.pptx`) Generator**:
  - Generate structured multi-slide decks from a topic, study notes, or uploaded material (`4–15` slides).
  - Builds downloadable widescreen `.pptx` files using `python-pptx` with embedded `Pillow` visual diagrams (`flow`, `layers`, `concept_map`, `comparison`) and title graphics.
  - Includes an in-browser **View Slides** previewer alongside one-click `.pptx` download.
- **Student Performance Analytics**: View student quiz attempts, average scores, and status (`Excellent`, `Good`, `Needs Improvement`) across your quizzes.

### 3. Student Learning Hub
- **Materials & Videos**: Search, open/download uploaded materials, and watch embedded lecture videos.
- **Attempt Published Quizzes**: Attempt only published quizzes (answers & explanations are withheld until submission), receive instant backend-graded scores, and review explanations per question.
- **Profile & Results**: View personal quiz history, overall accuracy, and per-attempt `Recharts` pie charts.
- **AI Academic Doubt Solver**:
  - Interactive multi-turn chat powered by Google Gemini (`POST /api/doubts/ask`).
  - Delivers plain-language explanations, step-by-step walkthroughs, concrete examples, and key term definitions.
  - Preserves conversation context for follow-up questions, supports switching past sessions, and provides **New Chat** / **Reset Chat** controls.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, React Router DOM, Recharts, Lucide React |
| Backend | Python 3.12, Flask, Flask-SQLAlchemy, Flask-JWT-Extended, Flask-CORS |
| Database | SQLite |
| AI Integration | Google Gemini API (`google-genai`) |
| Document & Deck Processing | `python-pptx`, `Pillow`, `pypdf` |
| Testing | `pytest` |

---

## Project Structure

```text
AI-LMS-Advanced/
├── .env.example
├── README.md
├── backend/
│   ├── app.py                     # Flask app factory, JWT callbacks, blueprint registration
│   ├── config.py                  # Environment configuration
│   ├── decorators.py              # @role_required and current-user helpers
│   ├── extensions.py              # SQLAlchemy, JWTManager, CORS instances
│   ├── models.py                  # User, TokenBlocklist, Material, Video, Quiz, Question,
│   │                              # QuizAttempt, GeneratedPPT, DoubtConversation, DoubtMessage
│   ├── requirements.txt
│   ├── .env.example
│   ├── routes/
│   │   ├── analytics.py           # Student profile & teacher performance analytics
│   │   ├── auth.py                # Register, login, logout, current user
│   │   ├── dashboard.py           # Role-protected overview stats
│   │   ├── doubts.py              # Multi-turn student doubt-solving endpoints
│   │   ├── materials.py           # Material upload, search, download, delete
│   │   ├── ppt.py                 # AI PPT generation, preview, download, delete
│   │   ├── quizzes.py             # AI quiz generation, edit, publish, attempt, grading
│   │   └── videos.py              # Video add, search, delete
│   ├── services/
│   │   ├── gemini_service.py      # Modular Gemini API calls & strict JSON validation
│   │   ├── material_service.py    # Safe file storage & PDF/TXT text extraction
│   │   └── ppt_service.py         # python-pptx + Pillow diagram deck builder & preview
│   └── tests/
│       ├── test_auth.py
│       ├── test_stage2.py
│       ├── test_stage3.py
│       └── test_stage4.py
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    ├── .env.example
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── components/
        │   ├── Navbar.jsx
        │   ├── ProtectedRoute.jsx
        │   ├── QuizQuestionEditor.jsx
        │   └── StatusAlert.jsx
        ├── context/
        │   └── AuthContext.jsx
        ├── pages/
        │   ├── AttemptQuiz.jsx
        │   ├── Login.jsx
        │   ├── Register.jsx
        │   ├── StudentDashboard.jsx
        │   ├── StudentProfile.jsx
        │   └── TeacherDashboard.jsx
        ├── services/
        │   └── api.js
        └── styles/
            └── theme.css
```

---

## Getting Started

### Prerequisites
- Python 3.10+
- Node.js 18+ and npm
- A Google Gemini API key

### 1. Clone the Repository
```bash
git clone https://github.com/<your-username>/AI-LMS-Advanced.git
cd AI-LMS-Advanced
```

### 2. Configure Environment Variables

Create `.env` files from the provided templates (**never commit `.env` files to GitHub**):

**Windows (PowerShell):**
```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
```

**macOS / Linux:**
```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

Edit `backend/.env` and set:
```env
FLASK_ENV=development
SECRET_KEY=your-random-flask-secret-key-at-least-32-chars
JWT_SECRET_KEY=your-random-jwt-secret-key-at-least-32-chars
JWT_ACCESS_TOKEN_EXPIRES_MINUTES=60
DATABASE_URL=sqlite:///lms_advanced.db
GEMINI_API_KEY=your-google-gemini-api-key
GEMINI_MODEL=gemini-3.5-flash-lite
FRONTEND_ORIGIN=http://localhost:3000
```

`frontend/.env` defaults to:
```env
VITE_API_BASE_URL=http://127.0.0.1:5000/api
```

### 3. Setup & Run the Backend (Port 5000)

**Windows (PowerShell):**
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

**macOS / Linux:**
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

The SQLite database initializes automatically at `backend/instance/lms_advanced.db`.

### 4. Setup & Run the Frontend (Port 3000)

In a second terminal:
```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

---

## Running Automated Tests

```bash
cd backend
pytest -v
```

*(On Windows without activating the venv: `.\venv\Scripts\python.exe -m pytest -v`)*

To verify the frontend production build:
```bash
cd frontend
npm run build
```

---

## API Overview

| Group | Method & Endpoint | Access | Description |
|---|---|---|---|
| Health | `GET /api/health` | Public | Service health check |
| Auth | `POST /api/auth/register` | Public | Register a `student` or `teacher` |
| Auth | `POST /api/auth/login` | Public | Login and receive JWT Bearer token |
| Auth | `POST /api/auth/logout` | Authenticated | Revoke active JWT token |
| Auth | `GET /api/auth/me` | Authenticated | Get current user profile |
| Dashboards | `GET /api/teacher/dashboard` | Teacher | Teacher stats summary |
| Dashboards | `GET /api/student/dashboard` | Student | Student stats summary |
| Materials | `GET /api/materials` | Authenticated | List or search uploaded materials |
| Materials | `POST /api/materials` | Teacher | Upload PDF/TXT/MD material |
| Materials | `GET /api/materials/<id>/download` | Authenticated | Download/view material |
| Materials | `DELETE /api/materials/<id>` | Teacher (Owner) | Delete own material |
| Videos | `GET /api/videos` | Authenticated | List or search videos |
| Videos | `POST /api/videos` | Teacher | Add video URL |
| Videos | `DELETE /api/videos/<id>` | Teacher (Owner) | Delete own video |
| Quizzes | `POST /api/quizzes/generate` | Teacher | Generate draft questions with Gemini |
| Quizzes | `POST /api/quizzes/regenerate-question` | Teacher | Regenerate a single question |
| Quizzes | `POST /api/quizzes` | Teacher | Save reviewed quiz as draft |
| Quizzes | `GET /api/quizzes/mine` | Teacher | List teacher's quizzes |
| Quizzes | `PUT /api/quizzes/<id>` | Teacher (Owner) | Edit saved quiz |
| Quizzes | `PATCH /api/quizzes/<id>/publish` | Teacher (Owner) | Publish or unpublish quiz |
| Quizzes | `DELETE /api/quizzes/<id>` | Teacher (Owner) | Delete own quiz |
| Quizzes | `GET /api/quizzes/published` | Student | List published quizzes |
| Quizzes | `GET /api/quizzes/<id>/attempt` | Student | Fetch published quiz without answers |
| Quizzes | `POST /api/quizzes/<id>/submit` | Student | Submit and grade quiz attempt |
| PPT | `POST /api/ppt/generate` | Teacher | Generate AI `.pptx` presentation |
| PPT | `GET /api/ppt/mine` | Teacher | List teacher's generated PPTs |
| PPT | `GET /api/ppt/<id>/preview` | Teacher (Owner) | Fetch slide preview JSON |
| PPT | `GET /api/ppt/<id>/download` | Teacher (Owner) | Download `.pptx` file |
| PPT | `DELETE /api/ppt/<id>` | Teacher (Owner) | Delete presentation |
| Doubts | `POST /api/doubts/ask` | Student | Ask academic doubt / follow-up |
| Doubts | `GET /api/doubts/conversations` | Student | List student's doubt sessions |
| Doubts | `GET /api/doubts/conversations/<id>` | Student (Owner) | Get conversation history |
| Doubts | `POST /api/doubts/conversations/<id>/reset` | Student (Owner) | Clear conversation messages |
| Doubts | `DELETE /api/doubts/conversations/<id>` | Student (Owner) | Delete conversation |
| Analytics | `GET /api/analytics/student-profile` | Student | Student's attempt history & accuracy |
| Analytics | `GET /api/analytics/teacher-overview` | Teacher | Student performance on teacher's quizzes |

---

## Security Notes Before Pushing to GitHub
- Ensure `backend/.env` and `frontend/.env` are excluded from git (`.gitignore`) so your `GEMINI_API_KEY`, `SECRET_KEY`, and `JWT_SECRET_KEY` are never committed.
- Also ignore `backend/venv/`, `backend/instance/`, `backend/uploads/`, `backend/generated_ppts/`, `frontend/node_modules/`, and `frontend/dist/`.

## Contributors
- S.Dahika
- M.Mounika
- P.V.Mohitha
