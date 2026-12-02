import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import Navbar from "../components/Navbar";
import StatusAlert from "../components/StatusAlert";
import { apiRequest } from "../services/api";

export default function AttemptQuiz() {
  const { quizId } = useParams();
  const navigate = useNavigate();

  const [quiz, setQuiz] = useState(null);
  const [answers, setAnswers] = useState({});
  const [submission, setSubmission] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadQuiz() {
      setLoading(true);
      setError("");
      try {
        const data = await apiRequest(`/quizzes/${quizId}/attempt`);
        if (!cancelled) {
          setQuiz(data.quiz);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Unable to load quiz.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadQuiz();
    return () => {
      cancelled = true;
    };
  }, [quizId]);

  const handleSelect = (questionId, option) => {
    if (submission) return;
    setAnswers((prev) => ({ ...prev, [String(questionId)]: option }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitting || submission || !quiz) return;
    setError("");
    setSubmitting(true);

    try {
      const result = await apiRequest(`/quizzes/${quizId}/submit`, {
        method: "POST",
        body: { answers },
      });
      setSubmission(result);
    } catch (err) {
      setError(err.message || "Failed to submit quiz.");
    } finally {
      setSubmitting(false);
    }
  };

  const resultsByQuestion = {};
  if (submission?.results) {
    for (const item of submission.results) {
      resultsByQuestion[item.question_id] = item;
    }
  }

  return (
    <>
      <Navbar />
      <main className="dashboard-main" style={{ maxWidth: "860px", margin: "0 auto" }}>
        <div className="section-header">
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={() => navigate("/student")}
          >
            <ArrowLeft size={16} />
            Back to Dashboard
          </button>
        </div>

        <StatusAlert type="error" message={error} />

        {loading ? (
          <div className="card">Loading quiz...</div>
        ) : (
          quiz && (
            <form onSubmit={handleSubmit}>
              <div className="card" style={{ marginBottom: "18px" }}>
                <h1 style={{ margin: "0 0 8px" }}>{quiz.topic}</h1>
                <div style={{ display: "flex", gap: 8 }}>
                  <span className="badge badge-info">{quiz.difficulty}</span>
                  <span className="badge badge-info">
                    {quiz.questions.length} questions
                  </span>
                </div>
              </div>

              {submission && (
                <StatusAlert
                  type="success"
                  message={`Score: ${submission.score} / ${submission.total_questions} (${submission.percentage}%)`}
                />
              )}

              <div className="card-list">
                {quiz.questions.map((q, idx) => {
                  const resItem = resultsByQuestion[q.id];
                  const selected = answers[String(q.id)] || "";

                  return (
                    <div key={q.id} className="card">
                      <p style={{ fontWeight: 700, marginTop: 0 }}>
                        Q{idx + 1}. {q.question}
                      </p>

                      {q.options.map((opt) => {
                        let rowClass = "option-row";
                        if (resItem) {
                          if (opt === resItem.correct_answer) {
                            rowClass += " correct";
                          } else if (
                            opt === selected &&
                            !resItem.is_correct
                          ) {
                            rowClass += " wrong";
                          }
                        }

                        return (
                          <label key={opt} className={rowClass}>
                            <input
                              type="radio"
                              name={`question-${q.id}`}
                              value={opt}
                              checked={selected === opt}
                              disabled={Boolean(submission)}
                              onChange={() => handleSelect(q.id, opt)}
                            />
                            <span>{opt}</span>
                          </label>
                        );
                      })}

                      {resItem && (
                        <div className="alert alert-info" style={{ marginTop: 10, marginBottom: 0 }}>
                          <strong>Correct Answer:</strong> {resItem.correct_answer}
                          <br />
                          <strong>Explanation:</strong> {resItem.explanation}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>

              {!submission && quiz.questions.length > 0 && (
                <div style={{ marginTop: "20px" }}>
                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={submitting}
                  >
                    {submitting ? "Submitting..." : "Submit Quiz"}
                  </button>
                </div>
              )}
            </form>
          )
        )}
      </main>
    </>
  );
}
