import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ allowedRoles, children }) {
  const { isAuthenticated, user, authLoading } = useAuth();

  if (authLoading) {
    return <div className="loading-screen">Verifying session...</div>;
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    const fallbackPath = user.role === "teacher" ? "/teacher" : "/student";
    return <Navigate to={fallbackPath} replace />;
  }

  return children;
}
