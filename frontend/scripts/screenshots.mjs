// Regenerates docs/screenshots from a fresh synthetic organization on the local stack.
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
const out = `${root}docs/screenshots`;
const ORG = "Örnek Market";
const RULES = [
  ["kira", "Kira"], ["maaş", "Maaş"], ["satış", "Satış geliri"], ["mal alımı", "Tedarikçi"],
  ["fatura", "Faturalar"], ["akaryakıt", "Ulaşım"], ["sgk", "Vergi ve SGK"],
];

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
async function seed() {
  const email = `screens-${randomBytes(6).toString("hex")}@example.com`;
  const registered = await call("/auth/register", {
    method: "POST", json: { email, password: randomBytes(24).toString("base64url"), org_name: ORG },
  });
  const org = { id: registered.org_id, name: ORG, role: "owner" };
  session = { token: registered.token, org, orgs: [org] };

  const account = await call("/accounts", { method: "POST", json: { name: "Ana hesap", opening_balance: "150000" } });
  const statement = execFileSync("python3", [`${root}backend/scripts/generate_demo.py`, "1", "--anomalies"]);
  const form = new FormData();
  form.set("file", new Blob([statement]), "demo.csv");
  form.set("mapping", JSON.stringify({
    header_row: 1, date: "Tarih", date_format: "dmy", description: "Açıklama",
    decimal: ",", amount: "Tutar", counterparty: "Karşı Taraf",
  }));
  await call(`/accounts/${account.id}/uploads`, { method: "POST", form });

  const categories = Object.fromEntries((await call("/categories")).map((c) => [c.name, c.id]));
  for (const [pattern, name] of RULES) {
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

async function capture() {
  const browser = await chromium.launch({ channel: "chrome" });
  const errors = [];
  try {
    const open = async (signedIn) => {
      const context = await browser.newContext({
        viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, locale: "tr-TR", reducedMotion: "reduce",
      });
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
      await page.screenshot({ path: `${out}/${name}.jpg`, type: "jpeg", quality: 85 });
      console.log(`wrote docs/screenshots/${name}.jpg`);
    };
    const visit = async (page, path, ready) => {
      await page.goto(new URL(path, base).href, { waitUntil: "networkidle" });
      await page.getByText(ready).first().waitFor();
    };

    const guest = await open(false);
    await visit(guest, "/", "Tekrar hoş geldiniz");
    await shoot(guest, "login");

    const page = await open(true);
    await visit(page, "/", "itibarıyla bakiye");
    await shoot(page, "dashboard");
    await page.getByRole("heading", { name: "Aylık gelir ve gider" })
      .evaluate((heading) => window.scrollTo(0, heading.closest("section").getBoundingClientRect().top + window.scrollY - 24));
    await shoot(page, "spending");
    await visit(page, "/islemler", "POS satış tahsilatı");
    await shoot(page, "transactions");
    await visit(page, "/tahmin", "Beklenen bakiye");
    await shoot(page, "forecast");
    await visit(page, "/anomaliler", "Olası çift ödeme");
    await shoot(page, "anomalies");

    if (process.argv.includes("--with-ask")) {
      await visit(page, "/sor", "Verilerinize Türkçe soru sorun.");
      await page.getByLabel("Sorunuz").fill("Param nereye gidiyor?");
      const reply = page.waitForResponse((r) => r.url().endsWith("/api/ask"), { timeout: 120_000 });
      await page.getByRole("button", { name: "Sor", exact: true }).click();
      const status = (await reply).status();
      if (status === 503) {
        throw new Error("--with-ask needs ANTHROPIC_API_KEY in .env; add it, run `docker compose up -d`, and try again");
      }
      if (status !== 200) throw new Error(`The question failed with ${status}; ask.jpg was not written`);
      await page.getByText("Çalışan SQL").click();
      await shoot(page, "ask");
      // Taken only now: without a real question the audit log is empty.
      await visit(page, "/denetim", "Zincir sağlam");
      await shoot(page, "audit");
    }
  } finally {
    await browser.close();
  }
  if (errors.length) throw new Error(`Page errors:\n${errors.join("\n")}`);
}

try {
  mkdirSync(out, { recursive: true });
  await seed();
  await capture();
} catch (error) {
  console.error(error.message);
  process.exit(1);
}
