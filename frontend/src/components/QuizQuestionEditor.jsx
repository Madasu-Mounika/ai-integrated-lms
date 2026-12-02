import { RefreshCw, Trash2 } from "lucide-react";

export default function QuizQuestionEditor({
  questions,
  onChange,
  onRegenerate = null,
  regeneratingIndex = null,
}) {
  const updateQuestion = (index, patch) => {
    const next = questions.map((q, idx) =>
      idx === index ? { ...q, ...patch } : q
    );
    onChange(next);
  };

  const handleTypeChange = (index, newType) => {
    const current = questions[index];
    if (newType === "true_false") {
      updateQuestion(index, {
        question_type: "true_false",
        options: ["True", "False"],
        correct_answer:
          current.correct_answer === "False" ? "False" : "True",
      });
    } else {
      const opts =
        current.options && current.options.length === 4
          ? current.options
          : ["Option A", "Option B", "Option C", "Option D"];
      updateQuestion(index, {
        question_type: "mcq",
        options: opts,
        correct_answer: opts.includes(current.correct_answer)
          ? current.correct_answer
          : opts[0],
      });
    }
  };

  const handleOptionChange = (qIndex, optIndex, value) => {
    const current = questions[qIndex];
    const oldVal = current.options[optIndex];
    const updatedOptions = current.options.map((opt, idx) =>
      idx === optIndex ? value : opt
    );
    const updatedAnswer =
      current.correct_answer === oldVal ? value : current.correct_answer;
    updateQuestion(qIndex, {
      options: updatedOptions,
      correct_answer: updatedOptions.includes(updatedAnswer)
        ? updatedAnswer
        : updatedOptions[0],
    });
  };

  const removeQuestion = (index) => {
    onChange(questions.filter((_, idx) => idx !== index));
  };

  return (
    <div className="card-list">
      {questions.map((q, idx) => (
        <div key={idx} className="card">
          <div className="section-header" style={{ marginBottom: "12px" }}>
            <strong>Question {idx + 1}</strong>
            <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
              {onRegenerate && (
                <button
                  type="button"
                  className="btn btn-outline btn-sm"
                  onClick={() => onRegenerate(idx)}
                  disabled={regeneratingIndex !== null}
                >
                  <RefreshCw size={14} />
                  {regeneratingIndex === idx ? "Regenerating..." : "Regenerate"}
                </button>
              )}
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={() => removeQuestion(idx)}
              >
                <Trash2 size={14} />
                Delete
              </button>
            </div>
          </div>

          <div className="form-row">
            <div className="form-group" style={{ gridColumn: "span 2" }}>
              <label className="form-label">Question Text</label>
              <input
                type="text"
                className="form-input"
                value={q.question}
                onChange={(e) =>
                  updateQuestion(idx, { question: e.target.value })
                }
              />
            </div>

            <div className="form-group">
              <label className="form-label">Type</label>
              <select
                className="form-select"
                value={q.question_type}
                onChange={(e) => handleTypeChange(idx, e.target.value)}
              >
                <option value="mcq">MCQ (4 Options)</option>
                <option value="true_false">True / False</option>
              </select>
            </div>
          </div>

          {q.question_type === "mcq" ? (
            <div className="form-row">
              {q.options.map((opt, optIdx) => (
                <div key={optIdx} className="form-group">
                  <label className="form-label">Option {optIdx + 1}</label>
                  <input
                    type="text"
                    className="form-input"
                    value={opt}
                    onChange={(e) =>
                      handleOptionChange(idx, optIdx, e.target.value)
                    }
                  />
                </div>
              ))}
            </div>
          ) : null}

          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Correct Answer</label>
              <select
                className="form-select"
                value={q.correct_answer}
                onChange={(e) =>
                  updateQuestion(idx, { correct_answer: e.target.value })
                }
              >
                {q.options.map((opt, optIdx) => (
                  <option key={optIdx} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group" style={{ gridColumn: "span 2" }}>
              <label className="form-label">Explanation</label>
              <input
                type="text"
                className="form-input"
                value={q.explanation || ""}
                onChange={(e) =>
                  updateQuestion(idx, { explanation: e.target.value })
                }
                placeholder="Explain why this answer is correct"
              />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
