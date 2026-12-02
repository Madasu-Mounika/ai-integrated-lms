import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import {
  apiRequest,
  clearAuthSession,
  getStoredToken,
  getStoredUser,
  saveAuthSession,
  setUnauthorizedHandler,
} from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => getStoredUser());
  const [token, setToken] = useState(() => getStoredToken());
  const [authLoading, setAuthLoading] = useState(() => Boolean(getStoredToken()));
  const [sessionMessage, setSessionMessage] = useState("");

  const handleSessionExpired = useCallback((message) => {
    setToken(null);
    setUser(null);
    setSessionMessage(message || "Your session has expired. Please log in again.");
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(handleSessionExpired);
    return () => setUnauthorizedHandler(null);
  }, [handleSessionExpired]);

  useEffect(() => {
    let cancelled = false;

    async function verifyStoredToken() {
      const existingToken = getStoredToken();
      if (!existingToken) {
        setAuthLoading(false);
        return;
      }

      try {
        const data = await apiRequest("/auth/me", { auth: true });
        if (!cancelled) {
          setUser(data.user);
          setToken(existingToken);
          saveAuthSession(existingToken, data.user);
        }
      } catch {
        if (!cancelled) {
          clearAuthSession();
          setToken(null);
          setUser(null);
        }
      } finally {
        if (!cancelled) {
          setAuthLoading(false);
        }
      }
    }

    verifyStoredToken();
    return () => {
      cancelled = true;
    };
  }, []);

  const login = async (email, password) => {
    setSessionMessage("");
    const data = await apiRequest("/auth/login", {
      method: "POST",
      body: { email, password },
      auth: false,
    });
    saveAuthSession(data.access_token, data.user);
    setToken(data.access_token);
    setUser(data.user);
    return data.user;
  };

  const register = async ({ name, email, password, role }) => {
    setSessionMessage("");
    return apiRequest("/auth/register", {
      method: "POST",
      body: { name, email, password, role },
      auth: false,
    });
  };

  const logout = async () => {
    const activeToken = getStoredToken();
    try {
      if (activeToken) {
        await apiRequest("/auth/logout", { method: "POST", auth: true });
      }
    } catch {
      // Clear local session even if the token already expired on the server
    } finally {
      clearAuthSession();
      setToken(null);
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: Boolean(token && user),
        authLoading,
        sessionMessage,
        clearSessionMessage: () => setSessionMessage(""),
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider.");
  }
  return ctx;
}
