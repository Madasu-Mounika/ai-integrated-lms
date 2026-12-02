import { LogOut, GraduationCap } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Navbar() {
  const { user, isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <header className="top-banner">
      <div className="top-banner-title">
        <GraduationCap size={24} />
        <span>AI Integrated Learning Management System</span>
      </div>

      {isAuthenticated && user && (
        <div className="top-banner-actions">
          <span>{user.name}</span>
          <span className="role-pill">{user.role}</span>
          <button
            type="button"
            className="btn btn-light"
            onClick={handleLogout}
          >
            <LogOut size={16} />
            Logout
          </button>
        </div>
      )}
    </header>
  );
}
