import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  BookOpen,
  ClipboardCheck,
  LayoutDashboard,
  MessageSquare,
  PlusCircle,
  RotateCcw,
  Search,
  Send,
  UserCircle,
  Video,
} from "lucide-react";
import Navbar from "../components/Navbar";
import StatusAlert from "../components/StatusAlert";
import { useAuth } from "../context/AuthContext";
import { apiFetchBlob, apiRequest } from "../services/api";

function getEmbedUrl(url) {
  if (url.includes("watch?v=")) {
    return url.replace("watch?v=", "embed/");
  }
  if (url.includes("youtu.be/")) {
    return url.replace("youtu.be/", "www.youtube.com/embed/");
  }
  return url;
}

export default function StudentDashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [active, setActive] = useState("overview");
  const [searchQuery, setSearchQuery] = useState("");
  const [dashboardData, setDashboardData] = useState(null);
  const [materials, setMaterials] = useState([]);
  const [videos, setVideos] = useState([]);
  const [quizzes, setQuizzes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // AI Doubt Solver chat state
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [chatMessages, setChatMessages] = useState([]);
  const [doubtInput, setDoubtInput] = useState("");
  const [askingDoubt, setAskingDoubt] = useState(false);
  const chatEndRef = useRef(null);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiRequest("/student/dashboard");
      setDashboardData(data);
    } catch (err) {
      setError(err.message || "Failed to load student dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchMaterials = useCallback(async (query = "") => {
    setError("");
    try {
      const qs = query ? `?query=${encodeURIComponent(query)}` : "";
      const data = await apiRequest(`/materials${qs}`);
      setMaterials(data.materials || []);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const fetchVideos = useCallback(async (query = "") => {
    setError("");
    try {
      const qs = query ? `?query=${encodeURIComponent(query)}` : "";
      const data = await apiRequest(`/videos${qs}`);
      setVideos(data.videos || []);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const fetchQuizzes = useCallback(async (query = "") => {
    setError("");
    try {
      const qs = query ? `?query=${encodeURIComponent(query)}` : "";
      const data = await apiRequest(`/quizzes/published${qs}`);
      setQuizzes(data.quizzes || []);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const fetchConversations = useCallback(async () => {
    setError("");
    try {
      const data = await apiRequest("/doubts/conversations");
      setConversations(data.conversations || []);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const loadConversation = async (convId) => {
    setError("");
    try {
      const data = await apiRequest(`/doubts/conversations/${convId}`);
      setActiveConvId(data.conversation.id);
      setChatMessages(data.conversation.messages || []);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    if (active === "doubt" && chatEndRef.current) {
      chatEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [chatMessages, active]);

  const switchTab = (tab) => {
    setError("");
    setSearchQuery("");
    setActive(tab);
    if (tab === "overview") loadOverview();
    if (tab === "materials") fetchMaterials("");
    if (tab === "videos") fetchVideos("");
    if (tab === "quizzes") fetchQuizzes("");
    if (tab === "doubt") fetchConversations();
  };

  const handleAskDoubt = async (e) => {
    e.preventDefault();
    if (askingDoubt) return;
    setError("");

    const trimmed = doubtInput.trim();
    if (!trimmed) {
      setError("Please type an academic question before sending.");
      return;
    }

    setAskingDoubt(true);
    try {
      const data = await apiRequest("/doubts/ask", {
        method: "POST",
        body: {
          question: trimmed,
          conversation_id: activeConvId,
        },
      });
      setActiveConvId(data.conversation.id);
      setChatMessages(data.conversation.messages || []);
      setDoubtInput("");
      fetchConversations();
    } catch (err) {
      setError(err.message || "Failed to get an answer from the AI tutor.");
    } finally {
      setAskingDoubt(false);
    }
  };

  const handleResetChat = async () => {
    setError("");
    if (!activeConvId) {
      setChatMessages([]);
      setDoubtInput("");
      return;
    }
    try {
      await apiRequest(`/doubts/conversations/${activeConvId}/reset`, {
        method: "POST",
      });
      setChatMessages([]);
      fetchConversations();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleStartNewChat = () => {
    setError("");
    setActiveConvId(null);
    setChatMessages([]);
    setDoubtInput("");
  };

  const handleSearch = (e) => {
    e.preventDefault();
    if (active === "materials") fetchMaterials(searchQuery);
    if (active === "videos") fetchVideos(searchQuery);
    if (active === "quizzes") fetchQuizzes(searchQuery);
  };

  const handleOpenMaterial = async (materialId) => {
    setError("");
    try {
      const blob = await apiFetchBlob(`/materials/${materialId}/download`);
      const url = window.URL.createObjectURL(blob);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err.message);
    }
  };

  const stats = dashboardData?.stats || {};

  return (
    <>
      <Navbar />
      <div className="dashboard-layout">
        <aside className="sidebar">
          <p className="sidebar-heading">Student Menu</p>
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
            <BookOpen size={18} />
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
            className={`sidebar-item ${active === "quizzes" ? "active" : ""}`}
            onClick={() => switchTab("quizzes")}
          >
            <ClipboardCheck size={18} />
            Attempt Quizzes
          </button>
          <button
            type="button"
            className={`sidebar-item ${active === "doubt" ? "active" : ""}`}
            onClick={() => switchTab("doubt")}
          >
            <MessageSquare size={18} />
            AI Doubt Solver
          </button>
          <button
            type="button"
            className="sidebar-item"
            onClick={() => navigate("/student-profile")}
          >
            <UserCircle size={18} />
            Profile & Results
          </button>
        </aside>

        <main className="dashboard-main">
          <StatusAlert type="error" message={error} />

          {active === "overview" && (
            <>
              <h1>Student Dashboard</h1>
              <p style={{ color: "#475569" }}>
                Signed in as <strong>{user?.name}</strong> ({user?.email})
              </p>

              {loading ? (
                <div className="card">Loading student learning hub...</div>
              ) : (
                <div className="stats-grid">
                  <div className="card">
                    <p className="stat-label">Available Materials</p>
                    <p className="stat-value">
                      {stats.available_materials_count ?? 0}
                    </p>
                  </div>
                  <div className="card">
                    <p className="stat-label">Available Videos</p>
                    <p className="stat-value">
                      {stats.available_videos_count ?? 0}
                    </p>
                  </div>
                  <div className="card">
                    <p className="stat-label">Published Quizzes</p>
                    <p className="stat-value">
                      {stats.published_quizzes_count ?? 0}
                    </p>
                  </div>
                  <div className="card">
                    <p className="stat-label">Quizzes Attempted</p>
                    <p className="stat-value">{stats.attempts_count ?? 0}</p>
                  </div>
                </div>
              )}
            </>
          )}

          {active === "materials" && (
            <>
              <h2>Learning Materials</h2>
              <form className="search-bar" onSubmit={handleSearch}>
                <input
                  type="text"
                  className="form-input"
                  placeholder="Search by topic or filename..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
                <button type="submit" className="btn btn-primary">
                  <Search size={16} />
                  Search
                </button>
              </form>

              <div className="card-list">
                {materials.length === 0 ? (
                  <div className="card">No learning materials found.</div>
                ) : (
                  materials.map((m) => (
                    <div key={m.id} className="card">
                      <strong>{m.topic}</strong>
                      <p style={{ margin: "6px 0", color: "#475569" }}>
                        {m.filename}
                      </p>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => handleOpenMaterial(m.id)}
                      >
                        Open Material
                      </button>
                    </div>
                  ))
                )}
              </div>
            </>
          )}

          {active === "videos" && (
            <>
              <h2>Educational Videos</h2>
              <form className="search-bar" onSubmit={handleSearch}>
                <input
                  type="text"
                  className="form-input"
                  placeholder="Search videos by topic..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
                <button type="submit" className="btn btn-primary">
                  <Search size={16} />
                  Search
                </button>
              </form>

              <div className="card-list">
                {videos.length === 0 ? (
                  <div className="card">No videos found.</div>
                ) : (
                  videos.map((v) => (
                    <div key={v.id} className="card">
                      <strong>{v.topic}</strong>
                      <div>
                        <iframe
                          className="video-frame"
                          src={getEmbedUrl(v.url)}
                          title={v.topic}
                          allowFullScreen
                        />
                      </div>
                    </div>
                  ))
                )}
              </div>
            </>
          )}

          {active === "quizzes" && (
            <>
              <h2>Published Quizzes</h2>
              <form className="search-bar" onSubmit={handleSearch}>
                <input
                  type="text"
                  className="form-input"
                  placeholder="Search quiz topic..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
                <button type="submit" className="btn btn-primary">
                  <Search size={16} />
                  Search
                </button>
              </form>

              <div className="card-list">
                {quizzes.length === 0 ? (
                  <div className="card">No published quizzes available yet.</div>
                ) : (
                  quizzes.map((q) => (
                    <div key={q.id} className="card">
                      <strong>{q.topic}</strong>
                      <div style={{ display: "flex", gap: 8, margin: "8px 0" }}>
                        <span className="badge badge-info">{q.difficulty}</span>
                        <span className="badge badge-info">
                          {q.question_count} questions
                        </span>
                      </div>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => navigate(`/attempt-quiz/${q.id}`)}
                      >
                        Attempt Quiz
                      </button>
                    </div>
                  ))
                )}
              </div>
            </>
          )}

          {active === "doubt" && (
            <>
              <div className="section-header">
                <h2>AI Academic Doubt Solver</h2>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    onClick={handleStartNewChat}
                    disabled={askingDoubt}
                  >
                    <PlusCircle size={15} />
                    New Chat
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={handleResetChat}
                    disabled={askingDoubt || chatMessages.length === 0}
                  >
                    <RotateCcw size={15} />
                    Reset Chat
                  </button>
                </div>
              </div>

              {conversations.length > 0 && (
                <div className="chat-sessions">
                  {conversations.slice(0, 6).map((conv) => (
                    <button
                      key={conv.id}
                      type="button"
                      className={`btn btn-sm ${
                        activeConvId === conv.id ? "btn-primary" : "btn-outline"
                      }`}
                      onClick={() => loadConversation(conv.id)}
                    >
                      {conv.title}
                    </button>
                  ))}
                </div>
              )}

              <div className="chat-shell">
                <div className="chat-messages">
                  {chatMessages.length === 0 ? (
                    <div
                      style={{
                        margin: "auto",
                        textAlign: "center",
                        color: "#475569",
                        maxWidth: "460px",
                      }}
                    >
                      <p style={{ fontWeight: 600, marginBottom: 6 }}>
                        Ask any academic question
                      </p>
                      <p style={{ fontSize: "0.9rem", margin: 0 }}>
                        Get step-by-step explanations, worked examples, and key
                        definitions. You can ask follow-up questions in the same
                        chat.
                      </p>
                    </div>
                  ) : (
                    chatMessages.map((msg, idx) => (
                      <div
                        key={msg.id || idx}
                        className={`chat-bubble ${
                          msg.role === "user" ? "user" : "assistant"
                        }`}
                      >
                        {msg.content}
                      </div>
                    ))
                  )}
                  {askingDoubt && (
                    <div className="chat-bubble assistant">
                      Thinking through your question...
                    </div>
                  )}
                  <div ref={chatEndRef} />
                </div>

                <form className="chat-input-bar" onSubmit={handleAskDoubt}>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="Ask a concept, formula, or follow-up question..."
                    value={doubtInput}
                    onChange={(e) => setDoubtInput(e.target.value)}
                    disabled={askingDoubt}
                  />
                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={askingDoubt}
                  >
                    <Send size={16} />
                    {askingDoubt ? "Sending..." : "Ask AI"}
                  </button>
                </form>
              </div>
            </>
          )}
        </main>
      </div>
    </>
  );
}
