import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import { api, type Config, type Me } from "./api";
import Admin from "./pages/Admin";
import Alerts from "./pages/Alerts";
import Find from "./pages/Find";
import Home from "./pages/Home";
import Landing from "./pages/Landing";
import Onboarding from "./pages/Onboarding";
import PoolPage from "./pages/PoolPage";

type Session = { config: Config; me: Me; setMe: (me: Me | null) => void; unread: number; refreshUnread: () => void };
const SessionContext = createContext<Session | null>(null);
export const useSession = (): Session => useContext(SessionContext)!;

export function Brand() {
  return <NavLink to="/" className="brand"><img src="/icon.svg" alt="" />Saath</NavLink>;
}

export default function App() {
  const [config, setConfig] = useState<Config | null>(null);
  const [me, setMe] = useState<Me | null | undefined>(undefined); // undefined = still loading
  const [unread, setUnread] = useState(0);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    api<Config>("/config").then(setConfig).catch(() => setFailed(true));
    api<Me>("/me").then(setMe).catch(() => setMe(null));
  }, []);

  const refreshUnread = useCallback(() => {
    api<{ unread: number }>("/notifications").then((n) => setUnread(n.unread)).catch(() => undefined);
  }, []);

  useEffect(() => {
    if (!me?.onboarded) return;
    refreshUnread();
    const timer = setInterval(refreshUnread, 60000);
    return () => clearInterval(timer);
  }, [me?.onboarded, refreshUnread]);

  if (failed) return <main className="shell"><p className="error">Could not reach the server. Reload to try again.</p></main>;
  if (!config || me === undefined) return <main className="shell" aria-busy="true" />;
  if (me === null) return <Landing config={config} onSignedIn={setMe} />;
  if (!me.onboarded) return <Onboarding me={me} onDone={setMe} />;

  return (
    <SessionContext.Provider value={{ config, me, setMe, unread, refreshUnread }}>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/find" element={<Find />} />
        <Route path="/pool/:id" element={<PoolPage />} />
        <Route path="/alerts" element={<Alerts />} />
        <Route path="/admin" element={<Admin />} />
        <Route path="*" element={<Home />} />
      </Routes>
      <nav className="tabs" aria-label="Main">
        <NavLink to="/" end className={({ isActive }) => (isActive ? "active" : "")}>My trips</NavLink>
        <NavLink to="/find" className={({ isActive }) => (isActive ? "active" : "")}>Find a cab</NavLink>
        <NavLink to="/alerts" className={({ isActive }) => (isActive ? "active" : "")}>
          Alerts{unread > 0 && <span className="badge" aria-label={`${unread} unread`}>{unread}</span>}
        </NavLink>
      </nav>
    </SessionContext.Provider>
  );
}
