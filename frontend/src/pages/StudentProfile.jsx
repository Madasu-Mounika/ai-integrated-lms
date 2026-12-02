import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import Navbar from "../components/Navbar";
import StatusAlert from "../components/StatusAlert";
import { apiRequest } from "../services/api";

export default function StudentProfile() {
  const navigate = useNavigate();
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadProfile() {
      setLoading(true);
      setError("");
      try {
        const data = await apiRequest("/analytics/student-profile");
        if (!cancelled) {
          setProfile(data);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Failed to load profile.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadProfile();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <>
      <Navbar />
      <main className="dashboard-main" style={{ maxWidth: "1080px", margin: "0 auto" }}>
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
          <div className="card">Loading profile...</div>
        ) : (
          profile && (
            <>
              <div className="card">
                <h1 style={{ marginTop: 0 }}>Student Profile</h1>
                <p>
                  <strong>Name:</strong> {profile.student.name} (
                  {profile.student.email})
                </p>
                <div className="stats-grid">
                  <div className="card">
                    <p className="stat-label">Tests Attempted</p>
                    <p className="stat-value">{profile.tests_attempted}</p>
                  </div>
                  <div className="card">
                    <p className="stat-label">Total Correct</p>
                    <p className="stat-value">{profile.total_correct}</p>
                  </div>
                  <div className="card">
                    <p className="stat-label">Overall Accuracy</p>
                    <p className="stat-value">{profile.overall_accuracy}%</p>
                  </div>
                </div>
              </div>

              <div className="analytics-grid">
                {profile.quiz_history.length === 0 ? (
                  <div className="card">No quiz attempts recorded yet.</div>
                ) : (
                  profile.quiz_history.map((item, idx) => {
                    const pieData = [
                      { name: "Correct", value: item.score },
                      { name: "Wrong", value: Math.max(0, item.total - item.score) },
                    ];

                    return (
                      <div key={item.attempt_id} className="card">
                        <h3 style={{ marginTop: 0 }}>
                          Attempt #{profile.quiz_history.length - idx}: {item.topic}
                        </h3>
                        <p>
                          <strong>Score:</strong> {item.score} / {item.total} (
                          {item.accuracy}%)
                        </p>
                        <div style={{ width: "100%", height: "240px" }}>
                          <ResponsiveContainer>
                            <PieChart>
                              <Pie
                                data={pieData}
                                dataKey="value"
                                nameKey="name"
                                outerRadius={85}
                                label
                              >
                                <Cell fill="#22c55e" />
                                <Cell fill="#ef4444" />
                              </Pie>
                              <Tooltip />
                            </PieChart>
                          </ResponsiveContainer>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </>
          )
        )}
      </main>
    </>
  );
}
