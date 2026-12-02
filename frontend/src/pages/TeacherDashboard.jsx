import { useCallback, useEffect, useState } from "react";
import {
  BarChart3,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Download,
  ExternalLink,
  Eye,
  FileUp,
  LayoutDashboard,
  Presentation,
  Sparkles,
  Trash2,
  Video,
  X,
} from "lucide-react";
import Navbar from "../components/Navbar";
import QuizQuestionEditor from "../components/QuizQuestionEditor";
import StatusAlert from "../components/StatusAlert";
import { useAuth } from "../context/AuthContext";
import { apiFetchBlob, apiRequest } from "../services/api";

export default function TeacherDashboard() {
  const { user } = useAuth();
  const [active, setActive] = useState("overview");
  const [feedback, setFeedback] = useState({ type: "", message: "" });

  // Overview
  const [dashboardData, setDashboardData] = useState(null);
  const [overviewLoading, setOverviewLoading] = useState(true);

  // Materials
  const [materials, setMaterials] = useState([]);
  const [materialTopic, setMaterialTopic] = useState("");
  const [materialFile, setMaterialFile] = useState(null);
  const [materialSubmitting, setMaterialSubmitting] = useState(false);

  // Videos
  const [videos, setVideos] = useState([]);
  const [videoTopic, setVideoTopic] = useState("");
  const [videoUrl, setVideoUrl] = useState("");
  const [videoSubmitting, setVideoSubmitting] = useState(false);

  // AI Quiz Generator
  const [quizTopic, setQuizTopic] = useState("");
  const [quizContent, setQuizContent] = useState("");
  const [selectedMaterialId, setSelectedMaterialId] = useState("");
  const [numQuestions, setNumQuestions] = useState(5);
  const [difficulty, setDifficulty] = useState("medium");
  const [questionType, setQuestionType] = useState("mcq");
  const [generatedQuestions, setGeneratedQuestions] = useState([]);
  const [generatingQuiz, setGeneratingQuiz] = useState(false);
  const [regeneratingIndex, setRegeneratingIndex] = useState(null);
  const [savingQuiz, setSavingQuiz] = useState(false);

  // My Quizzes
  const [myQuizzes, setMyQuizzes] = useState([]);
  const [editingQuizId, setEditingQuizId] = useState(null);
  const [editingTopic, setEditingTopic] = useState("");
  const [editingDifficulty, setEditingDifficulty] = useState("medium");
  const [editingQuestions, setEditingQuestions] = useState([]);
  const [savingEdit, setSavingEdit] = useState(false);

  // Student Performance
  const [performance, setPerformance] = useState([]);

  // AI PPT Generator
  const [pptTopic, setPptTopic] = useState("");
  const [pptContent, setPptContent] = useState("");
  const [pptMaterialId, setPptMaterialId] = useState("");
  const [numSlides, setNumSlides] = useState(6);
  const [generatingPpt, setGeneratingPpt] = useState(false);
  const [myPpts, setMyPpts] = useState([]);
  const [lastGeneratedPpt, setLastGeneratedPpt] = useState(null);
  const [pptPreview, setPptPreview] = useState(null);
  const [previewSlideIdx, setPreviewSlideIdx] = useState(0);
  const [loadingPreview, setLoadingPreview] = useState(false);

  const showSuccess = (message) => setFeedback({ type: "success", message });
  const showError = (message) => setFeedback({ type: "error", message });
  const clearFeedback = () => setFeedback({ type: "", message: "" });

  const loadOverview = useCallback(async () => {
    setOverviewLoading(true);
    try {
      const data = await apiRequest("/teacher/dashboard");
      setDashboardData(data);
    } catch (err) {
      showError(err.message || "Failed to load teacher overview.");
    } finally {
      setOverviewLoading(false);
    }
  }, []);

  const loadMaterials = useCallback(async () => {
    try {
      const data = await apiRequest("/materials");
      setMaterials(data.materials || []);
    } catch (err) {
      showError(err.message);
    }
  }, []);

  const loadVideos = useCallback(async () => {
    try {
      const data = await apiRequest("/videos");
      setVideos(data.videos || []);
    } catch (err) {
      showError(err.message);
    }
  }, []);

  const loadMyQuizzes = useCallback(async () => {
    try {
      const data = await apiRequest("/quizzes/mine");
      setMyQuizzes(data.quizzes || []);
    } catch (err) {
      showError(err.message);
    }
  }, []);

  const loadPerformance = useCallback(async () => {
    try {
      const data = await apiRequest("/analytics/teacher-overview");
      setPerformance(data.students || []);
    } catch (err) {
      showError(err.message);
    }
  }, []);

  const loadPpts = useCallback(async () => {
    try {
      const data = await apiRequest("/ppt/mine");
      setMyPpts(data.ppts || []);
    } catch (err) {
      showError(err.message);
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const switchTab = (tab) => {
    clearFeedback();
    setActive(tab);
    if (tab === "overview") loadOverview();
    if (tab === "materials" || tab === "quiz-gen" || tab === "ppt")
      loadMaterials();
    if (tab === "videos") loadVideos();
    if (tab === "my-quizzes") loadMyQuizzes();
    if (tab === "ppt") loadPpts();
    if (tab === "performance") loadPerformance();
  };

  // Materials actions
  const handleUploadMaterial = async (e) => {
    e.preventDefault();
    if (materialSubmitting) return;
    clearFeedback();

    if (!materialTopic.trim() || !materialFile) {
      showError("Please enter a topic and select a PDF, TXT, or MD file.");
      return;
    }

    const formData = new FormData();
    formData.append("topic", materialTopic.trim());
    formData.append("file", materialFile);

    setMaterialSubmitting(true);
    try {
      const data = await apiRequest("/materials", {
        method: "POST",
        body: formData,
      });
      showSuccess(data.message);
      setMaterialTopic("");
      setMaterialFile(null);
      e.target.reset();
      loadMaterials();
      loadOverview();
    } catch (err) {
      showError(err.message);
    } finally {
      setMaterialSubmitting(false);
    }
  };

  const handleOpenMaterial = async (materialId) => {
    clearFeedback();
    try {
      const blob = await apiFetchBlob(`/materials/${materialId}/download`);
      const url = window.URL.createObjectURL(blob);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err) {
      showError(err.message);
    }
  };

  const handleDeleteMaterial = async (materialId) => {
    clearFeedback();
    try {
      const data = await apiRequest(`/materials/${materialId}`, {
        method: "DELETE",
      });
      showSuccess(data.message);
      loadMaterials();
      loadOverview();
    } catch (err) {
      showError(err.message);
    }
  };

  // Video actions
  const handleAddVideo = async (e) => {
    e.preventDefault();
    if (videoSubmitting) return;
    clearFeedback();

    if (!videoTopic.trim() || !videoUrl.trim()) {
      showError("Please enter both video topic and URL.");
      return;
    }

    setVideoSubmitting(true);
    try {
      const data = await apiRequest("/videos", {
        method: "POST",
        body: { topic: videoTopic.trim(), url: videoUrl.trim() },
      });
      showSuccess(data.message);
      setVideoTopic("");
      setVideoUrl("");
      loadVideos();
      loadOverview();
    } catch (err) {
      showError(err.message);
    } finally {
      setVideoSubmitting(false);
    }
  };

  const handleDeleteVideo = async (videoId) => {
    clearFeedback();
    try {
      const data = await apiRequest(`/videos/${videoId}`, {
        method: "DELETE",
      });
      showSuccess(data.message);
      loadVideos();
      loadOverview();
    } catch (err) {
      showError(err.message);
    }
  };

  // AI Quiz actions
  const handleGenerateQuiz = async (e) => {
    e.preventDefault();
    if (generatingQuiz) return;
    clearFeedback();

    if (!quizTopic.trim() && !quizContent.trim() && !selectedMaterialId) {
      showError(
        "Enter a topic, paste study content, or choose an uploaded material."
      );
      return;
    }

    setGeneratingQuiz(true);
    try {
      const data = await apiRequest("/quizzes/generate", {
        method: "POST",
        body: {
          topic: quizTopic.trim(),
          content: quizContent.trim(),
          material_id: selectedMaterialId || null,
          num_questions: Number(numQuestions),
          difficulty,
          question_type: questionType,
        },
      });
      if (!quizTopic.trim() && data.topic) {
        setQuizTopic(data.topic);
      }
      setGeneratedQuestions(data.questions || []);
      showSuccess(
        `Generated ${data.questions?.length || 0} draft questions. Review, edit, or regenerate before saving.`
      );
    } catch (err) {
      showError(err.message);
    } finally {
      setGeneratingQuiz(false);
    }
  };

  const handleRegenerateQuestion = async (index) => {
    if (regeneratingIndex !== null) return;
    clearFeedback();
    setRegeneratingIndex(index);
    try {
      const data = await apiRequest("/quizzes/regenerate-question", {
        method: "POST",
        body: {
          topic: quizTopic.trim(),
          content: quizContent.trim(),
          material_id: selectedMaterialId || null,
          difficulty,
          question_type:
            generatedQuestions[index]?.question_type || questionType,
          existing_questions: generatedQuestions.map((q) => q.question),
        },
      });
      const updated = generatedQuestions.map((q, idx) =>
        idx === index ? data.question : q
      );
      setGeneratedQuestions(updated);
      showSuccess(`Question ${index + 1} regenerated.`);
    } catch (err) {
      showError(err.message);
    } finally {
      setRegeneratingIndex(null);
    }
  };

  const handleSaveQuiz = async () => {
    if (savingQuiz) return;
    clearFeedback();

    if (!quizTopic.trim()) {
      showError("Please enter a quiz topic name before saving.");
      return;
    }
    if (generatedQuestions.length === 0) {
      showError("Generate at least one question before saving.");
      return;
    }

    setSavingQuiz(true);
    try {
      const data = await apiRequest("/quizzes", {
        method: "POST",
        body: {
          topic: quizTopic.trim(),
          difficulty,
          questions: generatedQuestions,
        },
      });
      showSuccess(data.message);
      setGeneratedQuestions([]);
      setQuizContent("");
      loadOverview();
      loadMyQuizzes();
    } catch (err) {
      showError(err.message);
    } finally {
      setSavingQuiz(false);
    }
  };

  // Manage existing quizzes
  const handleTogglePublish = async (quiz) => {
    clearFeedback();
    try {
      const data = await apiRequest(`/quizzes/${quiz.id}/publish`, {
        method: "PATCH",
        body: { is_published: !quiz.is_published },
      });
      showSuccess(data.message);
      loadMyQuizzes();
      loadOverview();
    } catch (err) {
      showError(err.message);
    }
  };

  const startEditingQuiz = (quiz) => {
    clearFeedback();
    setEditingQuizId(quiz.id);
    setEditingTopic(quiz.topic);
    setEditingDifficulty(quiz.difficulty);
    setEditingQuestions(quiz.questions || []);
  };

  const handleSaveQuizEdits = async () => {
    if (savingEdit || !editingQuizId) return;
    clearFeedback();
    setSavingEdit(true);
    try {
      const data = await apiRequest(`/quizzes/${editingQuizId}`, {
        method: "PUT",
        body: {
          topic: editingTopic.trim(),
          difficulty: editingDifficulty,
          questions: editingQuestions,
        },
      });
      showSuccess(data.message);
      setEditingQuizId(null);
      loadMyQuizzes();
    } catch (err) {
      showError(err.message);
    } finally {
      setSavingEdit(false);
    }
  };

  const handleDeleteQuiz = async (quizId) => {
    clearFeedback();
    try {
      const data = await apiRequest(`/quizzes/${quizId}`, {
        method: "DELETE",
      });
      showSuccess(data.message);
      if (editingQuizId === quizId) setEditingQuizId(null);
      loadMyQuizzes();
      loadOverview();
    } catch (err) {
      showError(err.message);
    }
  };

  // AI PPT actions
  const handleGeneratePpt = async (e) => {
    e.preventDefault();
    if (generatingPpt) return;
    clearFeedback();

    if (!pptTopic.trim() && !pptContent.trim() && !pptMaterialId) {
      showError(
        "Enter a topic, paste study content, or choose an uploaded material."
      );
      return;
    }

    setGeneratingPpt(true);
    try {
      const data = await apiRequest("/ppt/generate", {
        method: "POST",
        body: {
          topic: pptTopic.trim(),
          content: pptContent.trim(),
          material_id: pptMaterialId || null,
          num_slides: Number(numSlides),
        },
      });
      setLastGeneratedPpt(data.ppt);
      showSuccess(data.message);
      loadPpts();
      loadOverview();
    } catch (err) {
      showError(err.message);
    } finally {
      setGeneratingPpt(false);
    }
  };

  const handleDownloadPpt = async (ppt) => {
    clearFeedback();
    try {
      const blob = await apiFetchBlob(`/ppt/${ppt.id}/download`);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      const safeName = (ppt.topic || "presentation")
        .replace(/[^a-zA-Z0-9_-]+/g, "_")
        .replace(/^_+|_+$/g, "");
      link.download = `${safeName || "presentation"}.pptx`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      showError(err.message);
    }
  };

  const handleDeletePpt = async (pptId) => {
    clearFeedback();
    try {
      const data = await apiRequest(`/ppt/${pptId}`, { method: "DELETE" });
      showSuccess(data.message);
      if (lastGeneratedPpt?.id === pptId) setLastGeneratedPpt(null);
      if (pptPreview?.ppt?.id === pptId) setPptPreview(null);
      loadPpts();
      loadOverview();
    } catch (err) {
      showError(err.message);
    }
  };

  const handleViewPpt = async (ppt) => {
    clearFeedback();
    setLoadingPreview(true);
    try {
      const data = await apiRequest(`/ppt/${ppt.id}/preview`);
      setPptPreview(data);
      setPreviewSlideIdx(0);
    } catch (err) {
      showError(err.message || "Failed to load presentation preview.");
    } finally {
      setLoadingPreview(false);
    }
  };

  const stats = dashboardData?.stats || {};
  const ownMaterials = materials.filter((m) => m.teacher_id === user?.id);

  return (
    <>
      <Navbar />
      <div className="dashboard-layout">
        <aside className="sidebar">
          <p className="sidebar-heading">Teacher Menu</p>
          <button
            type="button"
            className={`sidebar-item ${active === "overview" ? "active" : ""}`}
            onClick={() => switchTab("overview")}
          >
            <LayoutDashboard size={18} />
            Overview
          </button>
          <button
            type="button"
            className={`sidebar-item ${active === "materials" ? "active" : ""}`}
            onClick={() => switchTab("materials")}
          >
            <FileUp size={18} />
            Materials
          </button>
          <button
            type="button"
            className={`sidebar-item ${active === "videos" ? "active" : ""}`}
            onClick={() => switchTab("videos")}
          >
            <Video size={18} />
            Videos
          </button>
          <button
            type="button"
            className={`sidebar-item ${active === "quiz-gen" ? "active" : ""}`}
            onClick={() => switchTab("quiz-gen")}
          >
            <Sparkles size={18} />
            Generate AI Quiz
          </button>
          <button
            type="button"
            className={`sidebar-item ${active === "my-quizzes" ? "active" : ""}`}
            onClick={() => switchTab("my-quizzes")}
          >
            <ClipboardList size={18} />
            My Quizzes
          </button>
          <button
            type="button"
            className={`sidebar-item ${active === "ppt" ? "active" : ""}`}
            onClick={() => switchTab("ppt")}
          >
            <Presentation size={18} />
            Generate PPT
          </button>
          <button
            type="button"
            className={`sidebar-item ${active === "performance" ? "active" : ""}`}
            onClick={() => switchTab("performance")}
          >
            <BarChart3 size={18} />
            Student Performance
          </button>
        </aside>

        <main className="dashboard-main">
          <StatusAlert type={feedback.type} message={feedback.message} />

          {active === "overview" && (
            <>
              <div className="section-header">
                <div>
                  <h1>Teacher Dashboard</h1>
                  <p style={{ color: "#475569", margin: "4px 0 0" }}>
                    Signed in as <strong>{user?.name}</strong> ({user?.email})
                  </p>
                </div>
              </div>

              {overviewLoading ? (
                <div className="card">Loading teacher workspace...</div>
              ) : (
                <div className="stats-grid">
                  <div className="card">
                    <p className="stat-label">My Materials</p>
                    <p className="stat-value">{stats.materials_count ?? 0}</p>
                  </div>
                  <div className="card">
                    <p className="stat-label">My Videos</p>
                    <p className="stat-value">{stats.videos_count ?? 0}</p>
                  </div>
                  <div className="card">
                    <p className="stat-label">Total Quizzes</p>
                    <p className="stat-value">{stats.quizzes_count ?? 0}</p>
                  </div>
                  <div className="card">
                    <p className="stat-label">Published Quizzes</p>
                    <p className="stat-value">
                      {stats.published_quizzes_count ?? 0}
                    </p>
                  </div>
                  <div className="card">
                    <p className="stat-label">Generated PPTs</p>
                    <p className="stat-value">{stats.ppts_count ?? 0}</p>
                  </div>
                </div>
              )}
            </>
          )}

          {active === "materials" && (
            <>
              <div className="section-header">
                <h2>Learning Materials</h2>
              </div>

              <form className="card" onSubmit={handleUploadMaterial}>
                <div className="form-row">
                  <div className="form-group">
                    <label className="form-label">Topic</label>
                    <input
                      type="text"
                      className="form-input"
                      placeholder="e.g. Neural Networks"
                      value={materialTopic}
                      onChange={(e) => setMaterialTopic(e.target.value)}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">
                      File (PDF, TXT, or MD)
                    </label>
                    <input
                      type="file"
                      accept=".pdf,.txt,.md"
                      className="form-input"
                      onChange={(e) =>
                        setMaterialFile(e.target.files?.[0] || null)
                      }
                      required
                    />
                  </div>
                </div>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={materialSubmitting}
                >
                  {materialSubmitting ? "Uploading..." : "Upload Material"}
                </button>
              </form>

              <div className="card-list">
                {materials.length === 0 ? (
                  <div className="card">No learning materials uploaded yet.</div>
                ) : (
                  materials.map((m) => (
                    <div key={m.id} className="card">
                      <strong>{m.topic}</strong>
                      <p style={{ margin: "6px 0", color: "#475569" }}>
                        {m.filename}
                      </p>
                      <div className="card-actions">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleOpenMaterial(m.id)}
                        >
                          <BookOpen size={15} />
                          Open
                        </button>
                        {m.teacher_id === user?.id && (
                          <button
                            type="button"
                            className="btn btn-danger btn-sm"
                            onClick={() => handleDeleteMaterial(m.id)}
                          >
                            <Trash2 size={15} />
                            Delete
                          </button>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </>
          )}

          {active === "videos" && (
            <>
              <div className="section-header">
                <h2>Educational Videos</h2>
              </div>

              <form className="card" onSubmit={handleAddVideo}>
                <div className="form-row">
                  <div className="form-group">
                    <label className="form-label">Topic</label>
                    <input
                      type="text"
                      className="form-input"
                      placeholder="e.g. Operating Systems Scheduling"
                      value={videoTopic}
                      onChange={(e) => setVideoTopic(e.target.value)}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">YouTube / Video URL</label>
                    <input
                      type="url"
                      className="form-input"
                      placeholder="https://www.youtube.com/watch?v=..."
                      value={videoUrl}
                      onChange={(e) => setVideoUrl(e.target.value)}
                      required
                    />
                  </div>
                </div>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={videoSubmitting}
                >
                  {videoSubmitting ? "Adding..." : "Add Video"}
                </button>
              </form>

              <div className="card-list">
                {videos.length === 0 ? (
                  <div className="card">No videos added yet.</div>
                ) : (
                  videos.map((v) => (
                    <div key={v.id} className="card">
                      <strong>{v.topic}</strong>
                      <p style={{ margin: "6px 0", wordBreak: "break-all" }}>
                        <a href={v.url} target="_blank" rel="noreferrer">
                          {v.url} <ExternalLink size={13} />
                        </a>
                      </p>
                      {v.teacher_id === user?.id && (
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          onClick={() => handleDeleteVideo(v.id)}
                        >
                          <Trash2 size={15} />
                          Delete
                        </button>
                      )}
                    </div>
                  ))
                )}
              </div>
            </>
          )}

          {active === "quiz-gen" && (
            <>
              <div className="section-header">
                <h2>AI Quiz Generator</h2>
              </div>

              <form className="card" onSubmit={handleGenerateQuiz}>
                <div className="form-row">
                  <div className="form-group">
                    <label className="form-label">Quiz Topic / Title</label>
                    <input
                      type="text"
                      className="form-input"
                      placeholder="e.g. Backpropagation in Neural Networks"
                      value={quizTopic}
                      onChange={(e) => setQuizTopic(e.target.value)}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">
                      Source Uploaded Material (Optional)
                    </label>
                    <select
                      className="form-select"
                      value={selectedMaterialId}
                      onChange={(e) => setSelectedMaterialId(e.target.value)}
                    >
                      <option value="">-- None (use topic/text) --</option>
                      {ownMaterials.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.topic} ({m.filename})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="form-row">
                  <div className="form-group">
                    <label className="form-label">Number of Questions</label>
                    <input
                      type="number"
                      min="1"
                      max="20"
                      className="form-input"
                      value={numQuestions}
                      onChange={(e) => setNumQuestions(e.target.value)}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Difficulty</label>
                    <select
                      className="form-select"
                      value={difficulty}
                      onChange={(e) => setDifficulty(e.target.value)}
                    >
                      <option value="easy">Easy</option>
                      <option value="medium">Medium</option>
                      <option value="hard">Hard</option>
                    </select>
                  </div>
                  <div className="form-group">
                    <label className="form-label">Question Type</label>
                    <select
                      className="form-select"
                      value={questionType}
                      onChange={(e) => setQuestionType(e.target.value)}
                    >
                      <option value="mcq">Multiple Choice (MCQ)</option>
                      <option value="true_false">True / False</option>
                      <option value="mixed">Mixed (MCQ & True/False)</option>
                    </select>
                  </div>
                </div>

                <div className="form-group">
                  <label className="form-label">
                    Study Content / Context (Optional)
                  </label>
                  <textarea
                    rows={5}
                    className="form-textarea"
                    placeholder="Paste lecture notes or key concepts..."
                    value={quizContent}
                    onChange={(e) => setQuizContent(e.target.value)}
                  />
                </div>

                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={generatingQuiz}
                >
                  <Sparkles size={16} />
                  {generatingQuiz
                    ? "Generating with Gemini..."
                    : "Generate Preview Questions"}
                </button>
              </form>

              {generatedQuestions.length > 0 && (
                <div style={{ marginTop: "24px" }}>
                  <div className="section-header">
                    <h3>Preview & Edit Questions ({generatedQuestions.length})</h3>
                    <button
                      type="button"
                      className="btn btn-success"
                      onClick={handleSaveQuiz}
                      disabled={savingQuiz}
                    >
                      {savingQuiz ? "Saving..." : "Save Quiz as Draft"}
                    </button>
                  </div>

                  <QuizQuestionEditor
                    questions={generatedQuestions}
                    onChange={setGeneratedQuestions}
                    onRegenerate={handleRegenerateQuestion}
                    regeneratingIndex={regeneratingIndex}
                  />
                </div>
              )}
            </>
          )}

          {active === "my-quizzes" && (
            <>
              <div className="section-header">
                <h2>My Quizzes</h2>
              </div>

              {editingQuizId && (
                <div className="card" style={{ marginBottom: "20px" }}>
                  <div className="section-header">
                    <h3>Edit Quiz</h3>
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      onClick={() => setEditingQuizId(null)}
                    >
                      Cancel
                    </button>
                  </div>

                  <div className="form-row">
                    <div className="form-group">
                      <label className="form-label">Topic</label>
                      <input
                        type="text"
                        className="form-input"
                        value={editingTopic}
                        onChange={(e) => setEditingTopic(e.target.value)}
                      />
                    </div>
                    <div className="form-group">
                      <label className="form-label">Difficulty</label>
                      <select
                        className="form-select"
                        value={editingDifficulty}
                        onChange={(e) => setEditingDifficulty(e.target.value)}
                      >
                        <option value="easy">Easy</option>
                        <option value="medium">Medium</option>
                        <option value="hard">Hard</option>
                      </select>
                    </div>
                  </div>

                  <QuizQuestionEditor
                    questions={editingQuestions}
                    onChange={setEditingQuestions}
                  />

                  <div style={{ marginTop: "16px" }}>
                    <button
                      type="button"
                      className="btn btn-success"
                      onClick={handleSaveQuizEdits}
                      disabled={savingEdit}
                    >
                      {savingEdit ? "Saving Changes..." : "Save Changes"}
                    </button>
                  </div>
                </div>
              )}

              <div className="card-list">
                {myQuizzes.length === 0 ? (
                  <div className="card">
                    You have not saved any quizzes yet. Use Generate AI Quiz to
                    create one.
                  </div>
                ) : (
                  myQuizzes.map((quiz) => (
                    <div key={quiz.id} className="card">
                      <div className="section-header" style={{ marginBottom: 8 }}>
                        <div>
                          <strong>{quiz.topic}</strong>
                          <div style={{ display: "flex", gap: 8, marginTop: 6 }}>
                            <span
                              className={`badge ${
                                quiz.is_published
                                  ? "badge-published"
                                  : "badge-draft"
                              }`}
                            >
                              {quiz.is_published ? "Published" : "Draft"}
                            </span>
                            <span className="badge badge-info">
                              {quiz.difficulty}
                            </span>
                            <span className="badge badge-info">
                              {quiz.question_count} questions
                            </span>
                          </div>
                        </div>

                        <div className="card-actions" style={{ marginTop: 0 }}>
                          <button
                            type="button"
                            className={`btn btn-sm ${
                              quiz.is_published ? "btn-outline" : "btn-success"
                            }`}
                            onClick={() => handleTogglePublish(quiz)}
                          >
                            {quiz.is_published ? "Unpublish" : "Publish"}
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => startEditingQuiz(quiz)}
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            className="btn btn-danger btn-sm"
                            onClick={() => handleDeleteQuiz(quiz.id)}
                          >
                            Delete
                          </button>
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </>
          )}

          {active === "ppt" && (
            <>
              <div className="section-header">
                <h2>AI Presentation Generator (.pptx)</h2>
              </div>

              <form className="card" onSubmit={handleGeneratePpt}>
                <div className="form-row">
                  <div className="form-group">
                    <label className="form-label">Presentation Topic</label>
                    <input
                      type="text"
                      className="form-input"
                      placeholder="e.g. Introduction to Convolutional Neural Networks"
                      value={pptTopic}
                      onChange={(e) => setPptTopic(e.target.value)}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">
                      Source Uploaded Material (Optional)
                    </label>
                    <select
                      className="form-select"
                      value={pptMaterialId}
                      onChange={(e) => setPptMaterialId(e.target.value)}
                    >
                      <option value="">-- None (use topic/text) --</option>
                      {ownMaterials.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.topic} ({m.filename})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="form-group">
                    <label className="form-label">
                      Approximate Slides (4 - 15)
                    </label>
                    <input
                      type="number"
                      min="4"
                      max="15"
                      className="form-input"
                      value={numSlides}
                      onChange={(e) => setNumSlides(e.target.value)}
                    />
                  </div>
                </div>

                <div className="form-group">
                  <label className="form-label">
                    Educational Content / Notes (Optional)
                  </label>
                  <textarea
                    rows={5}
                    className="form-textarea"
                    placeholder="Paste lecture notes, outline points, or textbook excerpt..."
                    value={pptContent}
                    onChange={(e) => setPptContent(e.target.value)}
                  />
                </div>

                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={generatingPpt}
                >
                  <Presentation size={16} />
                  {generatingPpt
                    ? "Generating PowerPoint..."
                    : "Generate .pptx Presentation"}
                </button>
              </form>

              {lastGeneratedPpt && (
                <div className="card" style={{ marginTop: "16px" }}>
                  <div className="section-header" style={{ marginBottom: 0 }}>
                    <div>
                      <strong>Ready: {lastGeneratedPpt.topic}</strong>
                      <p style={{ margin: "4px 0 0", color: "#475569" }}>
                        {lastGeneratedPpt.slide_count} slides
                      </p>
                    </div>
                    <div className="card-actions" style={{ marginTop: 0 }}>
                      <button
                        type="button"
                        className="btn btn-outline"
                        onClick={() => handleViewPpt(lastGeneratedPpt)}
                        disabled={loadingPreview}
                      >
                        <Eye size={16} />
                        View Slides
                      </button>
                      <button
                        type="button"
                        className="btn btn-success"
                        onClick={() => handleDownloadPpt(lastGeneratedPpt)}
                      >
                        <Download size={16} />
                        Download .pptx
                      </button>
                    </div>
                  </div>
                </div>
              )}

              {pptPreview && (
                <div className="ppt-viewer-shell">
                  <div className="ppt-viewer-toolbar">
                    <strong>
                      Slide {previewSlideIdx + 1} of{" "}
                      {1 + (pptPreview.preview?.slides?.length || 0)} —{" "}
                      {pptPreview.ppt?.topic}
                    </strong>
                    <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        disabled={previewSlideIdx === 0}
                        onClick={() =>
                          setPreviewSlideIdx((i) => Math.max(0, i - 1))
                        }
                      >
                        <ChevronLeft size={15} />
                        Prev
                      </button>
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        disabled={
                          previewSlideIdx >=
                          (pptPreview.preview?.slides?.length || 0)
                        }
                        onClick={() =>
                          setPreviewSlideIdx((i) =>
                            Math.min(
                              pptPreview.preview?.slides?.length || 0,
                              i + 1
                            )
                          )
                        }
                      >
                        Next
                        <ChevronRight size={15} />
                      </button>
                      <button
                        type="button"
                        className="btn btn-success btn-sm"
                        onClick={() => handleDownloadPpt(pptPreview.ppt)}
                      >
                        <Download size={15} />
                        Download .pptx
                      </button>
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        onClick={() => setPptPreview(null)}
                      >
                        <X size={15} />
                        Close
                      </button>
                    </div>
                  </div>

                  {previewSlideIdx === 0 ? (
                    <div className="ppt-title-slide">
                      <h2>{pptPreview.preview?.deck_title}</h2>
                      <p>{pptPreview.preview?.subtitle}</p>
                      <p
                        style={{
                          marginTop: "28px",
                          fontSize: "0.88rem",
                          color: "#94a3b8",
                        }}
                      >
                        Prepared by{" "}
                        {pptPreview.preview?.author_name || user?.name} |
                        AI-LMS-Advanced
                      </p>
                    </div>
                  ) : (
                    (() => {
                      const slide =
                        pptPreview.preview?.slides?.[previewSlideIdx - 1];
                      if (!slide) return null;
                      return (
                        <div className="ppt-content-slide">
                          <div className="ppt-content-header">
                            <p className="ppt-content-section">
                              {slide.section || "Topic"}
                            </p>
                            <h3>{slide.title}</h3>
                          </div>

                          <div className="ppt-content-body">
                            <div>
                              {slide.summary && (
                                <p
                                  style={{
                                    marginTop: 0,
                                    fontWeight: 600,
                                    color: "#1976d2",
                                  }}
                                >
                                  {slide.summary}
                                </p>
                              )}

                              {(slide.points || []).map((pt, idx) => (
                                <p
                                  key={idx}
                                  style={{ margin: "0 0 10px", lineHeight: 1.5 }}
                                >
                                  {pt.heading ? (
                                    <>
                                      <strong>• {pt.heading}: </strong>
                                      {pt.detail}
                                    </>
                                  ) : (
                                    <>• {pt.detail}</>
                                  )}
                                </p>
                              ))}

                              {slide.takeaway && (
                                <div className="ppt-takeaway">
                                  <strong>Key Insight: </strong>
                                  {slide.takeaway}
                                </div>
                              )}
                            </div>

                            <div className="ppt-visual-panel">
                              <strong style={{ color: "#0f172a" }}>
                                {slide.visual?.title || "Visual Diagram"}
                              </strong>
                              {(slide.visual?.items || []).map((node, nIdx) => (
                                <div key={nIdx} className="ppt-visual-node">
                                  <strong style={{ fontSize: "0.9rem" }}>
                                    {nIdx + 1}. {node.label}
                                  </strong>
                                  {node.detail && (
                                    <p
                                      style={{
                                        margin: "4px 0 0",
                                        fontSize: "0.84rem",
                                        color: "#475569",
                                      }}
                                    >
                                      {node.detail}
                                    </p>
                                  )}
                                </div>
                              ))}
                            </div>
                          </div>
                        </div>
                      );
                    })()
                  )}
                </div>
              )}

              <h3 style={{ marginTop: "24px" }}>Generated Presentations</h3>
              <div className="card-list">
                {myPpts.length === 0 ? (
                  <div className="card">No presentations generated yet.</div>
                ) : (
                  myPpts.map((ppt) => (
                    <div key={ppt.id} className="card">
                      <div className="section-header" style={{ marginBottom: 0 }}>
                        <div>
                          <strong>{ppt.topic}</strong>
                          <div style={{ display: "flex", gap: 8, marginTop: 6 }}>
                            <span className="badge badge-info">
                              {ppt.slide_count} slides
                            </span>
                          </div>
                        </div>
                        <div className="card-actions" style={{ marginTop: 0 }}>
                          <button
                            type="button"
                            className="btn btn-outline btn-sm"
                            onClick={() => handleViewPpt(ppt)}
                            disabled={loadingPreview}
                          >
                            <Eye size={15} />
                            View
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => handleDownloadPpt(ppt)}
                          >
                            <Download size={15} />
                            Download .pptx
                          </button>
                          <button
                            type="button"
                            className="btn btn-danger btn-sm"
                            onClick={() => handleDeletePpt(ppt.id)}
                          >
                            <Trash2 size={15} />
                            Delete
                          </button>
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </>
          )}

          {active === "performance" && (
            <>
              <div className="section-header">
                <h2>Student Performance</h2>
              </div>
              <div className="card-list">
                {performance.length === 0 ? (
                  <div className="card">
                    No student quiz attempts recorded on your quizzes yet.
                  </div>
                ) : (
                  performance.map((stu) => (
                    <div key={stu.student_id} className="card">
                      <strong>{stu.name}</strong> ({stu.email})
                      <p style={{ margin: "6px 0" }}>
                        Tests Attempted: <strong>{stu.tests_attempted}</strong> |
                        Average Score: <strong>{stu.average_score}%</strong>
                      </p>
                      <span
                        className={`badge ${
                          stu.status === "Excellent"
                            ? "badge-published"
                            : stu.status === "Good"
                            ? "badge-info"
                            : "badge-danger"
                        }`}
                      >
                        {stu.status}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </>
          )}
        </main>
      </div>
    </>
  );
}
