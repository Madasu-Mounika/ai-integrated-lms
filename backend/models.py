"""SQLAlchemy database models for AI-LMS-Advanced."""

from datetime import datetime, timezone
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db


def utc_now():
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class User(db.Model):
    """Registered LMS user (student or teacher)."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'student' or 'teacher'
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    materials = db.relationship("Material", back_populates="teacher", cascade="all, delete-orphan")
    videos = db.relationship("Video", back_populates="teacher", cascade="all, delete-orphan")
    quizzes = db.relationship("Quiz", back_populates="teacher", cascade="all, delete-orphan")
    attempts = db.relationship("QuizAttempt", back_populates="student", cascade="all, delete-orphan")
    generated_ppts = db.relationship("GeneratedPPT", back_populates="teacher", cascade="all, delete-orphan")
    doubt_conversations = db.relationship(
        "DoubtConversation", back_populates="student", cascade="all, delete-orphan"
    )

    def set_password(self, raw_password: str) -> None:
        """Hash and store the user's password using Werkzeug."""
        self.password_hash = generate_password_hash(raw_password, method="pbkdf2:sha256")

    def check_password(self, raw_password: str) -> bool:
        """Verify a raw password against the stored password hash."""
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self) -> dict:
        """Serialize public user fields (never exposes password_hash)."""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class TokenBlocklist(db.Model):
    """Revoked JWT token identifiers (jti) for logout invalidation."""

    __tablename__ = "token_blocklist"

    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(64), unique=True, nullable=False, index=True)
    token_type = db.Column(db.String(20), nullable=False, default="access")
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)


class Material(db.Model):
    """Learning material uploaded by a teacher."""

    __tablename__ = "materials"

    id = db.Column(db.Integer, primary_key=True)
    topic = db.Column(db.String(200), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    teacher = db.relationship("User", back_populates="materials")


class Video(db.Model):
    """Educational video link added by a teacher."""

    __tablename__ = "videos"

    id = db.Column(db.Integer, primary_key=True)
    topic = db.Column(db.String(200), nullable=False)
    url = db.Column(db.String(500), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    teacher = db.relationship("User", back_populates="videos")


class Quiz(db.Model):
    """Quiz created by a teacher and optionally published to students."""

    __tablename__ = "quizzes"

    id = db.Column(db.Integer, primary_key=True)
    topic = db.Column(db.String(200), nullable=False)
    difficulty = db.Column(db.String(20), nullable=False, default="medium")
    is_published = db.Column(db.Boolean, nullable=False, default=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    teacher = db.relationship("User", back_populates="quizzes")
    questions = db.relationship(
        "Question",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="Question.order_index",
    )
    attempts = db.relationship("QuizAttempt", back_populates="quiz", cascade="all, delete-orphan")


class Question(db.Model):
    """Individual quiz question (MCQ or True/False) with explanation."""

    __tablename__ = "questions"

    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False)
    question_type = db.Column(db.String(20), nullable=False, default="mcq")
    question_text = db.Column(db.Text, nullable=False)
    options_json = db.Column(db.Text, nullable=False)
    correct_answer = db.Column(db.String(500), nullable=False)
    explanation = db.Column(db.Text, nullable=False, default="")
    order_index = db.Column(db.Integer, nullable=False, default=0)

    quiz = db.relationship("Quiz", back_populates="questions")


class QuizAttempt(db.Model):
    """Recorded student submission for a published quiz."""

    __tablename__ = "quiz_attempts"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    total_questions = db.Column(db.Integer, nullable=False)
    answers_json = db.Column(db.Text, nullable=False, default="{}")
    submitted_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    student = db.relationship("User", back_populates="attempts")
    quiz = db.relationship("Quiz", back_populates="attempts")


class GeneratedPPT(db.Model):
    """Metadata for PowerPoint decks generated by teachers."""

    __tablename__ = "generated_ppts"

    id = db.Column(db.Integer, primary_key=True)
    topic = db.Column(db.String(250), nullable=False)
    slide_count = db.Column(db.Integer, nullable=False)
    filename = db.Column(db.String(255), nullable=False, unique=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    teacher = db.relationship("User", back_populates="generated_ppts")


class DoubtConversation(db.Model):
    """Academic doubt-solving chat thread belonging to a student."""

    __tablename__ = "doubt_conversations"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = db.Column(db.String(200), nullable=False, default="Academic Doubt Session")
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    student = db.relationship("User", back_populates="doubt_conversations")
    messages = db.relationship(
        "DoubtMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="DoubtMessage.id",
    )


class DoubtMessage(db.Model):
    """Individual user or assistant turn inside a doubt conversation."""

    __tablename__ = "doubt_messages"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(
        db.Integer, db.ForeignKey("doubt_conversations.id", ondelete="CASCADE"), nullable=False
    )
    role = db.Column(db.String(20), nullable=False)  # 'user' or 'assistant'
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    conversation = db.relationship("DoubtConversation", back_populates="messages")
