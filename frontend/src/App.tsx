import { ArrowLeftRight, FileText, LayoutDashboard, LogOut, MessageCircleQuestion, Receipt, ScrollText, Sparkles, TriangleAlert, TrendingUp, Upload as UploadIcon, Users, Wallet } from "lucide-react";
import { Fragment, useEffect, useRef } from "react";
import { locale, t, useLang } from "./i18n";
import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth";
import Accounts from "./pages/Accounts";
import Anomalies from "./pages/Anomalies";
import Ask from "./pages/Ask";
import Audit from "./pages/Audit";
import Dashboard from "./pages/Dashboard";
import Documents from "./pages/Documents";
import Forecast from "./pages/Forecast";
import Invoices from "./pages/Invoices";
import Login from "./pages/Login";
import Members from "./pages/Members";
import Transactions from "./pages/Transactions";
import Upload from "./pages/Upload";
import { LangSwitch, Logo, TAGLINE } from "./ui";

const LINKS = [
  { to: "/", label: ["Pano", "Dashboard"], Icon: LayoutDashboard },
  { to: "/sor", label: ["Sor", "Ask"], Icon: MessageCircleQuestion, ai: true },
  { to: "/belgeler", label: ["Belgeler", "Documents"], Icon: FileText, ai: true },
  { to: "/faturalar", label: ["Faturalar", "Invoices"], Icon: Receipt },
  { to: "/tahmin", label: ["Tahmin", "Forecast"], Icon: TrendingUp },
  { to: "/anomaliler", label: ["Anomaliler", "Anomalies"], Icon: TriangleAlert, ai: true },
  { to: "/islemler", label: ["İşlemler", "Transactions"], Icon: ArrowLeftRight, ai: true },
  { to: "/yukle", label: ["Yükle", "Upload"], Icon: UploadIcon },
  { to: "/hesaplar", label: ["Hesaplar", "Accounts"], Icon: Wallet },
  { to: "/uyeler", label: ["Üyeler", "Members"], Icon: Users, ownerOnly: true },
  { to: "/denetim", label: ["Denetim", "Audit"], Icon: ScrollText, ownerOnly: true },
];

export default function App() {
  const lang = useLang();
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  // Remounting on a change of language redraws every text and fetches server messages again.
  return <Fragment key={lang}><Shell /></Fragment>;
}

function Shell() {
  const { session, logout, switchOrg } = useAuth();
  const { pathname } = useLocation();
  const menu = useRef<HTMLElement>(null);
  // On narrow screens the menu scrolls sideways and the current page can be out of sight.
  useEffect(() => {
    menu.current?.querySelector("a.active")?.scrollIntoView?.({ block: "nearest", inline: "center" });
  }, [pathname, session?.org.id]);
  if (!session) return <Login />;
  const owner = session.org.role === "owner";
  return (
    <div className="shell">
      <aside>
        <div className="brand">
          <Logo />
          <p className="tagline" lang="en">{TAGLINE}</p>
        </div>
        <nav ref={menu}>
          {LINKS.filter((link) => owner || !link.ownerOnly).map(({ to, label, Icon, ai }) => (
            <NavLink key={to} to={to} end={to === "/"}>
              <Icon size={18} aria-hidden />
              {t(label[0], label[1])}
              {ai && <span className="ai-mark" aria-hidden title={t("Yapay zekâ kullanır", "Uses AI")}><Sparkles size={13} /></span>}
            </NavLink>
          ))}
        </nav>
        <p className="legend"><Sparkles size={13} aria-hidden />{t("işareti yapay zekâ kullanan bölümleri gösterir", "marks the sections that use AI")}</p>
        <LangSwitch />
        <div className="who">
          <span className="avatar" aria-hidden>{session.org.name.slice(0, 1).toLocaleUpperCase(locale())}</span>
          <div>
            {session.orgs.length > 1 ? (
              <select aria-label={t("İşletme", "Business")} value={session.org.id} onChange={(e) => switchOrg(e.target.value)}>
                {session.orgs.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
              </select>
            ) : (
              <strong>{session.org.name}</strong>
            )}
            <small>{session.org.role === "owner" ? t("İşletme sahibi", "Owner") : t("Görüntüleyici", "Viewer")}</small>
          </div>
          <button className="icon-button" onClick={logout} aria-label={t("Çıkış yap", "Sign out")} title={t("Çıkış yap", "Sign out")}>
            <LogOut size={18} aria-hidden />
          </button>
        </div>
      </aside>
      {/* Changing organization remounts every page so no data carries over. */}
      <main key={session.org.id}>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/sor" element={<Ask />} />
          <Route path="/belgeler" element={<Documents />} />
          <Route path="/faturalar" element={<Invoices />} />
          <Route path="/tahmin" element={<Forecast />} />
          <Route path="/anomaliler" element={<Anomalies />} />
          <Route path="/islemler" element={<Transactions />} />
          <Route path="/yukle" element={<Upload />} />
          <Route path="/hesaplar" element={<Accounts />} />
          {owner && <Route path="/uyeler" element={<Members />} />}
          {owner && <Route path="/denetim" element={<Audit />} />}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
