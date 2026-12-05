import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Accounts from "./pages/Accounts";
import Dashboard from "./pages/Dashboard";
import Login from "./pages/Login";
import Transactions from "./pages/Transactions";
import Upload from "./pages/Upload";

export default function App() {
  const { session, logout, switchOrg } = useAuth();
  if (!session) return <Login />;
  return (
    <>
      <header>
        <strong>Finans Zekâsı</strong>
        <nav>
          <NavLink to="/" end>Pano</NavLink>
          <NavLink to="/islemler">İşlemler</NavLink>
          <NavLink to="/yukle">Yükle</NavLink>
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
          <Route path="/" element={<Dashboard />} />
          <Route path="/islemler" element={<Transactions />} />
          <Route path="/yukle" element={<Upload />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </>
  );
}
