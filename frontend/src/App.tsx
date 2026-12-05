import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Accounts from "./pages/Accounts";
import Login from "./pages/Login";

export default function App() {
  const { session, logout, switchOrg } = useAuth();
  if (!session) return <Login />;
  return (
    <>
      <header>
        <strong>Finans Zekâsı</strong>
        <nav>
          <NavLink to="/hesaplar">Hesaplar</NavLink>
        </nav>
        {session.orgs.length > 1 ? (
          <select aria-label="İşletme" value={session.org.id} onChange={(e) => switchOrg(e.target.value)}>
            {session.orgs.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
          </select>
        ) : (
          <span>{session.org.name}</span>
        )}
        <button className="quiet" onClick={logout}>Çıkış yap</button>
      </header>
      {/* Changing organization remounts every page so no data carries over. */}
      <main key={session.org.id}>
        <Routes>
          <Route path="/hesaplar" element={<Accounts />} />
          <Route path="*" element={<Navigate to="/hesaplar" replace />} />
        </Routes>
      </main>
    </>
  );
}
