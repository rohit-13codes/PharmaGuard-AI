import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode
} from "react";
import { setAuthToken, setUnauthorizedHandler } from "../services/apiClient";
import { platformApi } from "../services/platformApi";
import type { RoleName, UserOut } from "../types/api";

const TOKEN_STORAGE_KEY = "pharmaguard_access_token";

function getSafeStorage(): Storage | null {
  if (typeof window === "undefined") return null;
  const s = window.localStorage;
  return s && typeof s.getItem === "function" && typeof s.setItem === "function"
    ? s
    : null;
}

interface AuthContextValue {
  user: UserOut | null;
  initializing: boolean;
  selectedMedicineId: string;
  selectedMedicineName: string;
  setSelectedMedicine: (id: string, name: string) => void;
  hasAnyRole: (...roles: RoleName[]) => boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserOut | null>(null);
  const [initializing, setInitializing] = useState(true);
  const [selectedMedicineId, setSelectedMedicineId] = useState("");
  const [selectedMedicineName, setSelectedMedicineName] = useState("");

  const clearSession = useCallback(() => {
    setAuthToken(null);
    getSafeStorage()?.removeItem(TOKEN_STORAGE_KEY);
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(clearSession);
    const savedToken = getSafeStorage()?.getItem(TOKEN_STORAGE_KEY);
    if (!savedToken) {
      setInitializing(false);
      return;
    }
    setAuthToken(savedToken);
    platformApi
      .me()
      .then((me) => setUser(me))
      .catch(() => clearSession())
      .finally(() => setInitializing(false));
  }, [clearSession]);

  const login = async (email: string, password: string) => {
    const tokenResp = await platformApi.login(email, password);
    setAuthToken(tokenResp.access_token);
    getSafeStorage()?.setItem(TOKEN_STORAGE_KEY, tokenResp.access_token);
    setUser(tokenResp.user);
  };

  const logout = async () => {
    try {
      await platformApi.logout();
    } catch {
      // Clear local session regardless of server response on logout.
    }
    clearSession();
  };

  const hasAnyRole = (...roles: RoleName[]) =>
    Boolean(user && user.roles.some((r) => roles.includes(r)));

  const setSelectedMedicine = (id: string, name: string) => {
    setSelectedMedicineId(id);
    setSelectedMedicineName(name);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        initializing,
        selectedMedicineId,
        selectedMedicineName,
        setSelectedMedicine,
        hasAnyRole,
        login,
        logout
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }
  return ctx;
}
