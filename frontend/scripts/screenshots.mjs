// Regenerates docs/screenshots (English) and docs/screenshots/tr (Turkish) from fresh synthetic
// organizations on the local stack.
// Usage: npm run screenshots            (no model calls)
//        npm run screenshots -- --with-ask   (also asks one real, billed question; adds ask and audit)
import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const base = new URL(process.env.SCREENSHOT_URL ?? "http://localhost:8080");
if (!["localhost", "127.0.0.1"].includes(base.hostname)) {
  // Checked before any request: this script registers accounts and uploads data.
  console.error(`Refusing to run against ${base.hostname}: only localhost or 127.0.0.1 is allowed.`);
  process.exit(1);
}

const root = fileURLToPath(new URL("../..", import.meta.url));
const LANGUAGES = {
  en: {
    folder: "docs/screenshots", locale: "en-GB", org: "Sample Market", account: "Main account", flags: ["--english"],
    mapping: { date: "Date", description: "Description", decimal: ".", amount: "Amount", counterparty: "Counterparty" },
    rules: [
      ["rent", "Kira"], ["salary", "Maaş"], ["card sales", "Satış geliri"], ["stock purchase", "Tedarikçi"],
      ["bill", "Faturalar"], ["fuel", "Ulaşım"], ["social security", "Vergi ve SGK"],
    ],
    text: {
      login: "Welcome back", dashboard: "Balance as of", monthly: "Monthly income and expenses",
      transactions: "Card sales settlement", forecast: "Expected balance", anomalies: "Possible double payment",
      askReady: "Ask about your data in plain language.", question: "Your question", example: "Where does my money go?",
      ask: "Ask", sql: "SQL that ran", audit: "Chain intact",
    },
  },
  tr: {
    folder: "docs/screenshots/tr", locale: "tr-TR", org: "Örnek Market", account: "Ana hesap", flags: [],
    mapping: { date: "Tarih", description: "Açıklama", decimal: ",", amount: "Tutar", counterparty: "Karşı Taraf" },
    rules: [
      ["kira", "Kira"], ["maaş", "Maaş"], ["satış", "Satış geliri"], ["mal alımı", "Tedarikçi"],
      ["fatura", "Faturalar"], ["akaryakıt", "Ulaşım"], ["sgk", "Vergi ve SGK"],
    ],
    text: {
      login: "Tekrar hoş geldiniz", dashboard: "itibarıyla bakiye", monthly: "Aylık gelir ve gider",
      transactions: "POS satış tahsilatı", forecast: "Beklenen bakiye", anomalies: "Olası çift ödeme",
      askReady: "Verilerinize Türkçe soru sorun.", question: "Sorunuz", example: "Param nereye gidiyor?",
      ask: "Sor", sql: "Çalışan SQL", audit: "Zincir sağlam",
    },
  },
};

let session = null;

async function call(path, { method = "GET", json, form } = {}) {
  const headers = {};
  if (session) {
    headers.Authorization = `Bearer ${session.token}`;
    headers["X-Org-Id"] = session.org.id;
  }
  if (json) headers["Content-Type"] = "application/json";
  const response = await fetch(new URL(`/api${path}`, base), {
    method, headers, body: json ? JSON.stringify(json) : form, redirect: "error",
  });
  if (!response.ok) throw new Error(`${method} ${path} failed with ${response.status}`);
  return response.json();
}

// A throwaway account: the password is random and is never printed or stored.
async function seed(language) {
  session = null;
  const email = `screens-${randomBytes(6).toString("hex")}@example.com`;
  const registered = await call("/auth/register", {
    method: "POST", json: { email, password: randomBytes(24).toString("base64url"), org_name: language.org },
  });
  const org = { id: registered.org_id, name: language.org, role: "owner" };
  session = { token: registered.token, org, orgs: [org] };

  const account = await call("/accounts", { method: "POST", json: { name: language.account, opening_balance: "150000" } });
  const statement = execFileSync("python3", [`${root}backend/scripts/generate_demo.py`, "1", "--anomalies", ...language.flags]);
  const form = new FormData();
  form.set("file", new Blob([statement]), "demo.csv");
  form.set("mapping", JSON.stringify({ header_row: 1, date_format: "dmy", ...language.mapping }));
  await call(`/accounts/${account.id}/uploads`, { method: "POST", form });

  const categories = Object.fromEntries((await call("/categories")).map((c) => [c.name, c.id]));
  for (const [pattern, name] of language.rules) {
    const { items } = await call("/transactions?uncategorized=true&limit=200");
    const match = items.find((t) => t.description.replaceAll("İ", "i").toLocaleLowerCase("tr").includes(pattern));
    if (!match) throw new Error(`No uncategorized transaction matches the rule "${pattern}"`);
    await call(`/transactions/${match.id}`, {
      method: "PATCH", json: { category_id: categories[name], rule_pattern: pattern },
    });
  }
  const { open } = await call("/anomalies/scan", { method: "POST" });
  if (open === 0) throw new Error("The anomaly scan found nothing; the demo data should contain anomalies");
}

async function capture(code, language) {
  const { folder, text } = language;
  const browser = await chromium.launch({ channel: "chrome" });
  const errors = [];
  try {
    const open = async (signedIn) => {
      const context = await browser.newContext({
        viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, locale: language.locale, reducedMotion: "reduce",
      });
      await context.addInitScript((value) => localStorage.setItem("lang", value), code);
      if (signedIn) {
        await context.addInitScript((value) => sessionStorage.setItem("session", value), JSON.stringify(session));
      }
      const page = await context.newPage();
      page.on("pageerror", (error) => errors.push(error.message));
      return page;
    };
    const shoot = async (page, name) => {
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(1500); // lets charts finish drawing
      await page.screenshot({ path: `${root}${folder}/${name}.jpg`, type: "jpeg", quality: 85 });
      console.log(`wrote ${folder}/${name}.jpg`);
    };
    const visit = async (page, path, ready) => {
      await page.goto(new URL(path, base).href, { waitUntil: "networkidle" });
      await page.getByText(ready).first().waitFor();
    };

    const guest = await open(false);
    await visit(guest, "/", text.login);
    await shoot(guest, "login");

    const page = await open(true);
    await visit(page, "/", text.dashboard);
    await shoot(page, "dashboard");
    await page.getByRole("heading", { name: text.monthly })
      .evaluate((heading) => window.scrollTo(0, heading.closest("section").getBoundingClientRect().top + window.scrollY - 24));
    await shoot(page, "spending");
    await visit(page, "/islemler", text.transactions);
    await shoot(page, "transactions");
    await visit(page, "/tahmin", text.forecast);
    await shoot(page, "forecast");
    await visit(page, "/anomaliler", text.anomalies);
    await shoot(page, "anomalies");

    if (process.argv.includes("--with-ask")) {
      await visit(page, "/sor", text.askReady);
      await page.getByLabel(text.question).fill(text.example);
      const reply = page.waitForResponse((r) => r.url().endsWith("/api/ask"), { timeout: 120_000 });
      await page.getByRole("button", { name: text.ask, exact: true }).click();
      const status = (await reply).status();
      if (status === 503) {
        throw new Error("--with-ask needs ANTHROPIC_API_KEY in .env; add it, run `docker compose up -d`, and try again");
      }
      if (status !== 200) throw new Error(`The question failed with ${status}; ask.jpg was not written`);
      await page.getByText(text.sql).click();
      await shoot(page, "ask");
      // Taken only now: without a real question the audit log is empty.
      await visit(page, "/denetim", text.audit);
      await shoot(page, "audit");
    }
  } finally {
    await browser.close();
  }
  if (errors.length) throw new Error(`Page errors:\n${errors.join("\n")}`);
}

try {
  for (const [code, language] of Object.entries(LANGUAGES)) {
    mkdirSync(`${root}${language.folder}`, { recursive: true });
    await seed(language);
    await capture(code, language);
  }
} catch (error) {
  console.error(error.message);
  process.exit(1);
}
