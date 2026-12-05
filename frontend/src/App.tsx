import { ArrowLeftRight, LayoutDashboard, LogOut, MessageCircleQuestion, ScrollText, TriangleAlert, TrendingUp, Upload as UploadIcon, Wallet } from "lucide-react";
import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Accounts from "./pages/Accounts";
import Anomalies from "./pages/Anomalies";
import Ask from "./pages/Ask";
import Audit from "./pages/Audit";
import Dashboard from "./pages/Dashboard";
import Forecast from "./pages/Forecast";
import Login from "./pages/Login";
import Transactions from "./pages/Transactions";
import Upload from "./pages/Upload";
import { Logo } from "./ui";

const LINKS = [
  { to: "/", label: "Pano", Icon: LayoutDashboard },
  { to: "/sor", label: "Sor", Icon: MessageCircleQuestion },
  { to: "/tahmin", label: "Tahmin", Icon: TrendingUp },
  { to: "/anomaliler", label: "Anomaliler", Icon: TriangleAlert },
  { to: "/islemler", label: "İşlemler", Icon: ArrowLeftRight },
  { to: "/yukle", label: "Yükle", Icon: UploadIcon },
  { to: "/hesaplar", label: "Hesaplar", Icon: Wallet },
  { to: "/denetim", label: "Denetim", Icon: ScrollText, ownerOnly: true },
];

export default function App() {
  const { session, logout, switchOrg } = useAuth();
  if (!session) return <Login />;
  const owner = session.org.role === "owner";
  return (
    <div className="shell">
      <aside>
        <Logo />
        <nav>
          {LINKS.filter((link) => owner || !link.ownerOnly).map(({ to, label, Icon }) => (
            <NavLink key={to} to={to} end={to === "/"}>
              <Icon size={18} aria-hidden />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="who">
          <span className="avatar" aria-hidden>{session.org.name.slice(0, 1).toLocaleUpperCase("tr")}</span>
          <div>
            {session.orgs.length > 1 ? (
              <select aria-label="İşletme" value={session.org.id} onChange={(e) => switchOrg(e.target.value)}>
                {session.orgs.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
              </select>
            ) : (
              <strong>{session.org.name}</strong>
            )}
            <small>{session.org.role === "owner" ? "İşletme sahibi" : "Görüntüleyici"}</small>
          </div>
          <button className="icon-button" onClick={logout} aria-label="Çıkış yap" title="Çıkış yap">
            <LogOut size={18} aria-hidden />
          </button>
        </div>
      </aside>
      {/* Changing organization remounts every page so no data carries over. */}
      <main key={session.org.id}>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/sor" element={<Ask />} />
          <Route path="/tahmin" element={<Forecast />} />
          <Route path="/anomaliler" element={<Anomalies />} />
          <Route path="/islemler" element={<Transactions />} />
          <Route path="/yukle" element={<Upload />} />
          <Route path="/hesaplar" element={<Accounts />} />
          {owner && <Route path="/denetim" element={<Audit />} />}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
