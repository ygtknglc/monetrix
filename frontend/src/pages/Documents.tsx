import { FileText, Search, Sparkles } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { formatDate } from "../format";
import { useApi } from "../hooks";
import { t } from "../i18n";
import { Empty, Method, PageHead } from "../ui";

type Doc = { id: string; filename: string; pages: number; chunks: number; created_at: string | null };
type Hit = { document_id: string; filename: string; page: number; content: string; score: number };
type Answer = { status: "ok" | "unanswerable" | "empty"; answer: string | null; sources: Hit[] };
type Result = { kind: "answer"; answer: Answer } | { kind: "search"; hits: Hit[] };

const examples = () => [
  t("Kira sözleşmesini kaç gün önceden feshedebilirim?", "How many days' notice ends the lease?"),
  t("Tedarikçi faturasının ödeme vadesi ne?", "When is the supplier invoice due?"),
];

const problems = (status: number, message: string): string | undefined => {
  if (status === 503 && /Arama modeli|Embedding/.test(message))
    return t("Arama modeli yüklenemedi. İlk kullanımda model indirilir; internet bağlantısını kontrol edip yeniden deneyin.",
      "The search model could not be loaded. It is downloaded on first use; check the internet connection and try again.");
  return ({
    413: t("Belge en fazla 10 MB olabilir", "A document can be at most 10 MB"),
    429: t("Çok fazla soru sordunuz. Bir dakika bekleyip yeniden deneyin.", "Too many questions. Wait a minute and try again."),
    502: t("Yapay zekâ servisi cevap veremedi. Yeniden deneyin.", "The AI service could not answer. Try again."),
    503: t("Cevap için .env dosyasına ANTHROPIC_API_KEY ekleyip api servisini yeniden başlatın. “Yalnız ara” anahtarsız çalışır.",
      "To get answers, add ANTHROPIC_API_KEY to .env and restart the api service. “Search only” works without a key."),
  } as Record<number, string>)[status];
};

const date = (value: string | null) => (value ? formatDate(value.slice(0, 10)) : "—");

function Sources({ hits }: { hits: Hit[] }) {
  return (
    <ol className="sources">
      {hits.map((hit, i) => (
        <li key={`${hit.document_id}-${hit.page}-${i}`} className="card">
          <div className="card-head">
            <strong>{hit.filename}</strong>
            <small>{t(`Sayfa ${hit.page}`, `Page ${hit.page}`)}</small>
          </div>
          <p className="excerpt">{hit.content}</p>
        </li>
      ))}
    </ol>
  );
}

export default function Documents() {
  const owner = useAuth().session?.org.role === "owner";
  const list = useApi<Doc[]>("/documents");
  const [file, setFile] = useState<File | null>(null);
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [removing, setRemoving] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<"" | "upload" | "ask" | "search" | "delete" | "read">("");
  const navigate = useNavigate();
  const orgId = useAuth().session?.org.id;

  async function run(kind: typeof busy, action: () => Promise<void>) {
    setBusy(kind);
    setMessage("");
    setError("");
    try {
      await action();
    } catch (e) {
      setError((e instanceof ApiError && problems(e.status, e.message)) || (e as Error).message);
    } finally {
      setBusy("");
    }
  }

  const upload = (event: FormEvent) => {
    event.preventDefault();
    if (!file) return setError(t("Önce bir PDF seçin.", "Choose a PDF first."));
    const body = new FormData();
    body.set("file", file);
    return run("upload", async () => {
      const doc = await api<Doc>("/documents", { method: "POST", body });
      setMessage(t(`${doc.filename} eklendi: ${doc.pages} sayfa.`, `${doc.filename} added: ${doc.pages} pages.`));
      setFile(null);
      list.reload();
    });
  };

  const read = async (doc: Doc) => {
    setBusy("read");
    setMessage("");
    setError("");
    try {
      const fields = await api(`/documents/${doc.id}/read-invoice`, { method: "POST" });
      navigate("/faturalar", { state: { draft: fields, orgId } });
    } catch (e) {
      const status = e instanceof ApiError ? e.status : 0;
      const noKey = t("Faturayı okumak için .env dosyasına ANTHROPIC_API_KEY ekleyip api servisini yeniden başlatın. Faturayı Faturalar sayfasından elle de girebilirsiniz.",
        "To read invoices, add ANTHROPIC_API_KEY to .env and restart the api service. You can also enter the invoice by hand on the Invoices page.");
      setError(status === 503 ? noKey : problems(status, (e as Error).message) || (e as Error).message);
      setBusy("");
    }
  };

  const ask = (event: FormEvent) => {
    event.preventDefault();
    setResult(null);
    return run("ask", async () => {
      const answer = await api<Answer>("/documents/ask", { method: "POST", body: JSON.stringify({ question }) });
      setResult({ kind: "answer", answer });
    });
  };

  const search = () => {
    if (question.trim().length < 3) return setError(t("En az 3 karakter yazın.", "Type at least 3 characters."));
    setResult(null);
    return run("search", async () => {
      const reply = await api<{ hits: Hit[] }>("/documents/search", { method: "POST", body: JSON.stringify({ query: question }) });
      setResult({ kind: "search", hits: reply.hits });
    });
  };

  const remove = (doc: Doc) =>
    run("delete", async () => {
      await api(`/documents/${doc.id}`, { method: "DELETE" });
      setRemoving("");
      setResult(null);
      setMessage(t(`${doc.filename} silindi.`, `${doc.filename} deleted.`));
      list.reload();
    });

  const docs = list.data ?? [];
  return (
    <>
      <PageHead title={t("Belgeler", "Documents")}
        hint={t("Fatura ve sözleşmelerinizi yükleyin, içlerinde arayın ve soru sorun.", "Upload your invoices and contracts, search them and ask questions.")}
        method={<Method ai>{t("Anlamsal arama ve yapay zekâ", "Semantic search and AI")}</Method>} />
      {message && <p role="status">{message}</p>}
      {(error || list.error) && <p role="alert">{error || list.error}</p>}

      {owner && (
        <form onSubmit={upload} className="card stack">
          <label className="dropzone">
            <span className="icon-tile" aria-hidden><FileText /></span>
            <strong aria-hidden>{file ? file.name : t("PDF'i sürükleyin ya da seçmek için tıklayın", "Drop a PDF here, or click to choose")}</strong>
            <small aria-hidden>{t("Metin içeren PDF, en fazla 10 MB ve 200 sayfa", "PDF with a text layer, up to 10 MB and 200 pages")}</small>
            <input aria-label={t("Belge dosyası", "Document file")} type="file" accept=".pdf,application/pdf"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </label>
          <div className="row">
            <button disabled={busy !== "" || !file}>{busy === "upload" ? t("Okunuyor…", "Reading…") : t("Belgeyi ekle", "Add document")}</button>
            <small className="muted">{t("Metin bu sunucuda parçalara ayrılıp vektöre çevrilir; belge dışarı gönderilmez.", "The text is split and embedded on this server; the document is not sent anywhere.")}</small>
          </div>
        </form>
      )}

      {list.data && docs.length === 0 && (
        <Empty icon={<FileText />}>
          {owner ? t("Henüz belge yok. İlk PDF'inizi yukarıdan ekleyin.", "No documents yet. Add your first PDF above.")
            : t("Henüz belge yok. İşletme sahibi belge ekleyebilir.", "No documents yet. The owner can add some.")}
        </Empty>
      )}
      {docs.length > 0 && (
        <div className="card flush scroll">
          <table>
            <thead><tr><th>{t("Belge", "Document")}</th><th className="num">{t("Sayfa", "Pages")}</th><th>{t("Eklenme", "Added")}</th>{owner && <th className="num">{t("İşlem", "Action")}</th>}</tr></thead>
            <tbody>
              {docs.map((doc) => (
                <tr key={doc.id}>
                  <td><strong>{doc.filename}</strong></td>
                  <td className="num">{doc.pages}</td>
                  <td>{date(doc.created_at)}</td>
                  {owner && (
                    <td className="num">
                      {removing === doc.id ? (
                        <>
                          <button disabled={busy !== ""} onClick={() => remove(doc)}>{t("Evet, sil", "Yes, delete")}</button>{" "}
                          <button className="quiet" onClick={() => setRemoving("")}>{t("Vazgeç", "Cancel")}</button>
                        </>
                      ) : (
                        <div className="actions">
                          <button className="secondary" disabled={busy !== ""} onClick={() => read(doc)}><Sparkles size={16} aria-hidden />{t("Faturayı oku", "Read invoice")}</button>
                          <button className="secondary" onClick={() => setRemoving(doc.id)}>{t("Sil", "Delete")}</button>
                        </div>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {owner && docs.length > 0 && (
        <p className="muted note">
          {t("“Faturayı oku” belgenin metnini dış bir yapay zekâ servisine gönderir. IBAN, kimlik, telefon ve kayıtlı karşı taraf adları gizlenir; ilk kez görülen bir firmanın adı ve adresi açık gider.",
            "“Read invoice” sends the document's text to an external AI service. IBANs, ID and phone numbers and known counterparty names are masked; the name and address of a new vendor are sent as they are.")}
        </p>
      )}
      {busy === "read" && <p role="status" className="ai-status">{t("Yapay zekâ faturayı okuyor…", "AI is reading the invoice…")}</p>}

      {docs.length > 0 && (
        <form className="card ask ai-surface" onSubmit={ask}>
          <label>{t("Belgelere sorun", "Ask your documents")}
            <textarea rows={2} required minLength={3} maxLength={500} value={question} onChange={(e) => setQuestion(e.target.value)} />
          </label>
          <div className="row">
            {examples().map((example) => (
              <button type="button" key={example} className="secondary chip" onClick={() => setQuestion(example)}>{example}</button>
            ))}
            <button type="button" className="secondary" disabled={busy !== ""} onClick={search}><Search size={16} aria-hidden />{t("Yalnız ara", "Search only")}</button>
            <button className="send ai-button" disabled={busy !== ""}><Sparkles size={16} aria-hidden />{t("Sor", "Ask")}</button>
          </div>
          <p className="muted note">
            {t("“Sor” en ilgili bölümleri bulur ve IBAN, kimlik, telefon ve karşı taraf adlarını maskeleyerek dış bir yapay zekâ servisine gönderir. “Yalnız ara” hiçbir şeyi dışarı göndermez.",
              "“Ask” finds the most relevant passages and sends them to an external AI service with IBANs, ID and phone numbers and counterparty names masked. “Search only” sends nothing out.")}
          </p>
        </form>
      )}

      {(busy === "ask" || busy === "search") && <p role="status" className="ai-status">{busy === "ask" ? t("Yapay zekâ belgelerinizi okuyor…", "AI is reading your documents…") : t("Aranıyor…", "Searching…")}</p>}
      {result?.kind === "answer" && (
        <div className="stack">
          {result.answer.answer && (
            <div className="card ai-surface">
              <Method ai>{t("Belgelere dayanan cevap", "Answer from your documents")}</Method>
              <p className="explanation">{result.answer.answer}</p>
            </div>
          )}
          {result.answer.status === "unanswerable" && <p role="status">{t("Bulunan bölümler bu soruyu cevaplamıyor. En yakın bölümler aşağıda.", "The passages found do not answer this question. The closest ones are below.")}</p>}
          {result.answer.status === "empty" && <p role="status">{t("Aranacak belge yok.", "There are no documents to search.")}</p>}
          {result.answer.sources.length > 0 && <h2>{t("Kaynaklar", "Sources")}</h2>}
          <Sources hits={result.answer.sources} />
        </div>
      )}
      {result?.kind === "search" && (
        <div className="stack">
          <h2>{t("En yakın bölümler", "Closest passages")}</h2>
          {result.hits.length === 0 ? <p role="status">{t("Sonuç yok.", "No results.")}</p> : <Sources hits={result.hits} />}
        </div>
      )}
    </>
  );
}
