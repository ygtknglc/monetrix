/** Words that come from the server or the database, shown in the interface language. */
import { getLang } from "./i18n";

// The server writes most messages in Turkish and the older ones in English.
const FROM_ENGLISH: Record<string, string> = {
  "Not authenticated": "Oturum açmanız gerekiyor",
  "No access to this organization": "Bu işletmeye erişiminiz yok",
  "Owner role required": "Bu işlemi yalnız işletme sahibi yapabilir",
  "Email already registered": "Bu e-posta zaten kayıtlı",
  "Invalid email or password": "E-posta ya da parola hatalı",
  "Too many failed logins, try again later": "Çok fazla hatalı giriş. Bir süre sonra yeniden deneyin",
  "No registered user with this email": "Bu e-postayla kayıtlı kullanıcı yok",
  "Already a member": "Bu kişi zaten üye",
  "Not a member": "Bu kişi üye değil. Sayfayı yenileyin",
  "Cannot remove the last owner": "Son işletme sahibi çıkarılamaz",
  "Anomaly not found": "Bulgu bulunamadı. Sayfayı yenileyin",
  "Document not found": "Belge bulunamadı. Sayfayı yenileyin",
  "Invoice not found": "Fatura bulunamadı. Sayfayı yenileyin",
  "Transaction not found": "İşlem bulunamadı. Sayfayı yenileyin",
  "This payment is not available for the invoice": "Bu ödeme bu fatura için seçilemiyor. Sayfayı yenileyin",
  "Embedding model is not available": "Arama modeli yüklenemedi",
};

const FROM_TURKISH: [RegExp, string][] = [
  [/^Sorgu çok uzun\.$/, "The query is too long."],
  [/^Sorgu güvenle yeniden yazılamadı\.$/, "The query could not be rewritten safely."],
  [/^Sorgu ayrıştırılamadı\.$/, "The query could not be parsed."],
  [/^Yalnız tek bir sorguya izin verilir\.$/, "Only a single query is allowed."],
  [/^Yalnız SELECT sorgularına izin verilir\.$/, "Only SELECT queries are allowed."],
  [/^İzin verilmeyen SQL öğesi: (.*)$/, "SQL element not allowed: $1"],
  [/^Özyinelemeli sorguya izin verilmez\.$/, "Recursive queries are not allowed."],
  [/^Yazan veya kilitleyen sorguya izin verilmez\.$/, "Queries that write or lock are not allowed."],
  [/^İzin verilmeyen veri türü\.$/, "Data type not allowed."],
  [/^İzin verilmeyen tablo ifadesi\.$/, "Table expression not allowed."],
  [/^Bu kaynağa izin verilmiyor: (.*)$/, "This source is not allowed: $1"],
  [/^Sütun adlarını yeniden adlandıran takma adlara izin verilmez\.$/, "Aliases that rename columns are not allowed."],
  [/^Tanınmayan sütun: (.*)$/, "Unknown column: $1"],
  [/^Sorguda çok fazla metin birleştirme var\.$/, "The query concatenates too much text."],
  [/^Sorgu sonucu çok büyük\.$/, "The query result is too large."],
  [/^Sorgu zaman aşımına uğradı\.$/, "The query timed out."],
  [/^Model isteği başarısız oldu\.$/, "The model request failed."],
  [/^Bu soru eldeki verilerle cevaplanamıyor\.$/, "This question cannot be answered with the available data."],
  [/^Sorgu veritabanında çalıştırılamadı\.$/, "The database could not run the query."],
  [/^Soru beklenmeyen bir hata nedeniyle cevaplanamadı\.$/, "The question could not be answered because of an unexpected error."],
  [/^Yalnız CSV veya XLSX dosyaları desteklenir$/, "Only CSV or XLSX files are supported"],
  [/^Dosyada en fazla (\d+) işlem satırı olabilir$/, "A file can hold at most $1 transaction rows"],
  [/^Dosya metin tabanlı bir CSV değil$/, "The file is not a text CSV"],
  [/^Dosya kodlaması okunamadı \(UTF-8 veya Windows-1254 olmalı\)$/, "Unreadable encoding (use UTF-8 or Windows-1254)"],
  [/^CSV dosyası bozuk$/, "The CSV file is damaged"],
  [/^XLSX dosyasının açılmış boyutu çok büyük$/, "The XLSX file is too large when unpacked"],
  [/^XLSX dosyası okunamadı$/, "The XLSX file could not be read"],
  [/^Tutar sütunu ya da borç ve alacak sütunları seçilmeli$/, "Choose an amount column, or debit and credit columns"],
  [/^Tutar okunamadı$/, "Unreadable amount"],
  [/^Tarih okunamadı$/, "Unreadable date"],
  [/^Başlık satırı dosyada yok$/, "The header row is not in the file"],
  [/^Sütun bulunamadı: (.*)$/, "Column not found: $1"],
  [/^Açıklama boş$/, "Empty description"],
  [/^Borç ve alacaktan tam olarak biri dolu olmalı$/, "Exactly one of debit and credit must be filled"],
  [/^Hesap bulunamadı$/, "Account not found"],
  [/^Bulgu bu sırada değişti\. Yeniden deneyin\.$/, "The finding changed in the meantime. Try again."],
  [/^Sütun eşleştirmesi geçersiz$/, "Invalid column mapping"],
  [/^Yapay zekâ anahtarı yapılandırılmamış$/, "No AI key is configured"],
  [/^Çok fazla istek gönderdiniz\. Bir dakika bekleyin\.$/, "Too many requests. Wait a minute."],
  [/^Yapay zekâ servisine ulaşılamadı$/, "The AI service could not be reached"],
  [/^İşlem bulunamadı$/, "Transaction not found"],
  [/^Belge bir fatura için çok uzun\.$/, "The document is too long to be an invoice."],
  [/^Belgede fatura bulunamadı\.$/, "No invoice was found in the document."],
  [/^Kategori bulunamadı$/, "Category not found"],
  [/^Kural deseni en az 3 karakter olmalı$/, "A rule needs at least 3 characters"],
  [/^Dosya en fazla 5 MB olabilir$/, "A file can be at most 5 MB"],
  [/^Yalnız PDF dosyaları yüklenebilir\.$/, "Only PDF files can be uploaded."],
  [/^Şifreli PDF okunamaz\.$/, "Encrypted PDFs cannot be read."],
  [/^Belge en fazla (\d+) sayfa olabilir\.$/, "A document can have at most $1 pages."],
  [/^PDF okunamadı\.$/, "The PDF could not be read."],
  [/^Belgede okunabilir metin yok\. Taranmış \(resim\) PDF'ler desteklenmiyor\.$/, "The document has no readable text. Scanned (image) PDFs are not supported."],
  [/^Belge çok uzun\.$/, "The document is too long."],
  [/^Belge en fazla 10 MB olabilir$/, "A document can be at most 10 MB"],
];

export function serverText(message: string): string {
  if (getLang() === "tr") return FROM_ENGLISH[message] ?? message;
  const known = FROM_TURKISH.find(([pattern]) => pattern.test(message));
  return known ? message.replace(known[0], known[1]) : message;
}

// Categories are stored under their Turkish names; only the built-in ones exist.
const CATEGORIES: Record<string, string> = {
  "Satış geliri": "Sales", "Diğer gelir": "Other income", Kira: "Rent", Maaş: "Salaries",
  "Vergi ve SGK": "Tax and social security", Tedarikçi: "Suppliers", Faturalar: "Utility bills",
  Ulaşım: "Transport", Yemek: "Meals", "Banka masrafı": "Bank fees",
  "Yazılım ve abonelik": "Software and subscriptions", "Diğer gider": "Other expenses",
  Transfer: "Transfer", Kategorisiz: "Uncategorized",
};

export const categoryName = (name: string) => (getLang() === "tr" ? name : CATEGORIES[name] ?? name);
