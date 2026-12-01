import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { z } from "zod";
import { request, ApiError, type RequestOptions } from "../services/api";
import {
  analysisSchema,
  ideaSchema,
  profileSchema,
  sessionSchema,
  type Analysis,
  type Idea,
  type Profile,
} from "../services/contracts";

interface Workspace {
  token: string | null;
  email: string;
  demo: boolean;
  profile: Profile | null;
  ideas: Idea[];
  analysis: Analysis | null;
  notice: string;
  setNotice: (text: string) => void;
  setProfile: (value: Profile) => void;
  login: (email: string, password: string) => Promise<boolean>;
  logout: () => Promise<void>;
  setDemo: (value: boolean) => void;
  loadIdeas: () => Promise<void>;
  loadAnalysis: (body?: Record<string, unknown>) => Promise<Analysis>;
  call: <T>(
    path: string,
    schema: z.ZodType<T> | null,
    options?: RequestOptions,
  ) => Promise<T>;
}
const WorkspaceContext = createContext<Workspace | null>(null);
export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const location = useLocation();
  const navigate = useNavigate();
  const demo = new URLSearchParams(location.search).get("mode") === "demo";
  const [token, setToken] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [expires, setExpires] = useState(0);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [ideas, setIdeas] = useState<Idea[]>([]);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [notice, setNotice] = useState("");
  const generation = useRef(0);
  const clear = useCallback(() => {
    generation.current++;
    setToken(null);
    setEmail("");
    setExpires(0);
    setProfile(null);
    setIdeas([]);
    setAnalysis(null);
  }, []);
  const expire = useCallback(() => {
    clear();
    setNotice("Your session ended. Sign in again to continue.");
    navigate("/auth/login");
  }, [clear, navigate]);
  useEffect(() => {
    window.addEventListener("idea-session-expired", expire);
    return () => window.removeEventListener("idea-session-expired", expire);
  }, [expire]);
  useEffect(() => {
    if (!expires) return;
    const timer = window.setTimeout(expire, Math.max(0, expires - Date.now()));
    return () => window.clearTimeout(timer);
  }, [expires, expire]);
  const call = useCallback(
    <T,>(
      path: string,
      schema: z.ZodType<T> | null,
      options: RequestOptions = {},
    ) => request(path, schema, { ...options, token: token || undefined, demo }),
    [token, demo],
  );
  const login = async (identity: string, password: string) => {
    if (demo) throw new ApiError("demo_only");
    const session = await request("/auth/login", sessionSchema, {
      method: "POST",
      data: { email: identity, password },
    });
    let loadedProfile: Profile | null = null;
    try {
      loadedProfile = await request("/profile", profileSchema, {
        token: session.access_token,
      });
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) {
        clear();
        throw error;
      }
    }
    // Activate only after the profile check: otherwise Auth can unmount before
    // a profile-service error is displayed or the onboarding route is chosen.
    clear();
    setToken(session.access_token);
    setEmail(identity);
    setExpires(Date.now() + session.expires_in * 1000);
    setProfile(loadedProfile);
    return loadedProfile !== null;
  };
  const logout = async () => {
    if (demo) {
      navigate("/");
      return;
    }
    try {
      if (token) await request("/auth/logout", null, { method: "POST", token });
      setNotice("You have signed out.");
    } catch {
      setNotice("Signed out on this device. Server sign-out was unavailable.");
    } finally {
      clear();
      navigate("/auth/login");
    }
  };
  const loadIdeas = useCallback(async () => {
    const at = generation.current;
    const result = await call("/ideas?limit=100&offset=0", z.array(ideaSchema));
    if (at === generation.current) setIdeas(result);
  }, [call]);
  const loadAnalysis = useCallback(
    async (body: Record<string, unknown> = {}) => {
      const at = generation.current;
      const result = await call("/niches/analyze", analysisSchema, {
        method: "POST",
        data: body,
        timeout: 25000,
      });
      if (at === generation.current) setAnalysis(result);
      return result;
    },
    [call],
  );
  const setDemo = (value: boolean) => {
    const search = new URLSearchParams(location.search);
    if (value) search.set("mode", "demo");
    else search.delete("mode");
    navigate({ pathname: location.pathname, search: search.toString() });
  };
  return (
    <WorkspaceContext.Provider
      value={{
        token,
        email,
        demo,
        profile,
        setProfile,
        ideas,
        analysis,
        notice,
        setNotice,
        login,
        logout,
        setDemo,
        loadIdeas,
        loadAnalysis,
        call,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}
export function useWorkspace() {
  const value = useContext(WorkspaceContext);
  if (!value) throw new Error("Workspace provider missing");
  return value;
}
