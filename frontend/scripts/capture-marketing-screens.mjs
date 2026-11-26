// Captures the marketing site's app screenshots (SCREENS in src/features/marketing/site.ts).
//
//   node scripts/capture-marketing-screens.mjs           # seed a fresh demo studio, then capture
//   node scripts/capture-marketing-screens.mjs --reuse   # sign in to the demo studio in marketing-demo.example.json
//
// Needs the local stack running (web on :3000 proxying the API on :8000, dev outbox enabled).
// CLAUDE.md hard rule 1: the demo studio has NO photos and this script never opens gallery,
// selection, guest, people or poster routes. All names below are fictional.

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { chromium } from "@playwright/test";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(HERE, "..", "public", "marketing", "screens");
const CREDS = path.join(HERE, "marketing-demo.example.json");
const BASE = process.env.MARKETING_BASE_URL ?? "http://localhost:3000";
const REUSE = process.argv.includes("--reuse");

const rupees = (n) => n * 100;

/* ---------------- API helpers (share cookies with the browser context) ---------------- */

async function api(ctx, method, url, body) {
  const cookies = await ctx.cookies(BASE);
  const csrf = cookies.find((c) => c.name === "csrf_token")?.value;
  const res = await ctx.request.fetch(`${BASE}${url}`, {
    method,
    data: body,
    headers: csrf ? { "X-CSRF-Token": csrf } : {},
  });
  const text = await res.text();
  if (!res.ok()) throw new Error(`${method} ${url} → ${res.status()}: ${text.slice(0, 400)}`);
  return text ? JSON.parse(text) : null;
}

async function waitForSignupToken(ctx, email) {
  for (let i = 0; i < 40; i += 1) {
    const items = await (await ctx.request.get(`${BASE}/api/v1/dev/outbox`)).json();
    const mail = items.find((m) => m.to === email && /verify-email\?signup=/.test(m.body));
    if (mail) return mail.body.match(/verify-email\?signup=([\w-]+)/)[1];
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error("Sign-up email never reached the dev outbox");
}

/* ---------------- Demo data (fictional) ---------------- */

const CREW = [
  { name: "Imran Qureshi", role: "Photographer", rate: 9000 },
  { name: "Neha Bansal", role: "Photographer", rate: 8000 },
  { name: "Karan Mehta", role: "Videographer", rate: 10000 },
  { name: "Sahil Arora", role: "Drone operator", rate: 7000 },
  { name: "Pooja Rawat", role: "Assistant", rate: 3500 },
  { name: "Vikram Joshi", role: "Videographer", rate: 9500 },
];

const CLIENTS = [
  { name: "Aditi & Rohan Malhotra", city: "Jaipur" },
  { name: "Sneha & Arjun Kapoor", city: "Udaipur" },
  { name: "Meera & Kabir Sethi", city: "Delhi" },
  { name: "Ishita & Varun Agarwal", city: "Jaipur" },
  { name: "Riya & Dev Khanna", city: "Delhi" },
  { name: "Tanvi & Nikhil Gupta", city: "Udaipur" },
  { name: "Ananya & Siddharth Rao", city: "Delhi" },
  { name: "Kavya & Aman Jain", city: "Jaipur" },
];

const fn = (name, date, venue, start, crew = [], extra = {}) => ({
  name,
  event_date: date,
  venue,
  start_time: start,
  crew,
  ...extra,
});

// crew indexes refer to CREW. Kabir/Meera and Ishita/Varun share 2027-01-24 with Imran: the clash.
const BOOKINGS = [
  {
    client: 0,
    title: "Aditi & Rohan wedding",
    total: 450000,
    advance: 150000,
    functions: [
      fn("Haldi", "2026-12-10", "Samode Haveli, Jaipur", "10:00", [1, 4]),
      fn("Mehendi", "2026-12-10", "Samode Haveli, Jaipur", "16:00", [1, 4]),
      fn("Sangeet", "2026-12-11", "Rambagh Palace, Jaipur", "19:00", [0, 2, 4]),
      fn("Wedding", "2026-12-12", "Rambagh Palace, Jaipur", "18:30", [0, 1, 2, 3]),
      fn("Reception", "2026-12-13", "ITC Rajputana, Jaipur", "20:00", [0, 2]),
    ],
    contacts: [
      { name: "Sunita Malhotra", phone: "+919812300011", relation: "Bride's mother" },
      { name: "Rajat Malhotra", phone: "+919812300012", relation: "Bride's brother" },
    ],
  },
  {
    client: 1,
    title: "Sneha & Arjun wedding",
    total: 625000,
    advance: 200000,
    functions: [
      fn("Mehendi", "2027-01-08", "The Leela Palace, Udaipur", "15:00", [1, 4]),
      fn("Sangeet", "2027-01-08", "The Leela Palace, Udaipur", "20:00", [0, 2, 5]),
      fn("Wedding", "2027-01-09", "Jagmandir Island Palace, Udaipur", "17:00", [0, 1, 2, 3, 5]),
      fn("Reception", "2027-01-10", "Oberoi Udaivilas, Udaipur", "19:30", [0, 2]),
    ],
    contacts: [{ name: "Harish Kapoor", phone: "+919812300021", relation: "Groom's father" }],
  },
  {
    client: 2,
    title: "Meera & Kabir wedding",
    total: 380000,
    advance: 100000,
    functions: [
      fn("Haldi", "2027-01-23", "Sethi residence, Vasant Vihar, Delhi", "11:00", [1]),
      fn("Wedding", "2027-01-24", "The Taj Mahal Hotel, Delhi", "19:00", [0, 2, 4]),
      fn("Reception", "2027-01-25", "The Leela Palace, Delhi", "20:00", [0, 2]),
    ],
    contacts: [{ name: "Anjali Sethi", phone: "+919812300031", relation: "Bride's sister" }],
  },
  {
    client: 3,
    title: "Ishita & Varun wedding",
    total: 295000,
    advance: 75000,
    functions: [
      fn("Mehendi", "2027-01-23", "Agarwal Farms, Jaipur", "16:00", [5]),
      fn("Wedding", "2027-01-24", "Fairmont Jaipur", "18:00", [0, 5, 3]),
    ],
    contacts: [{ name: "Manoj Agarwal", phone: "+919812300041", relation: "Bride's father" }],
  },
  {
    client: 4,
    title: "Riya & Dev wedding",
    total: 340000,
    advance: 0,
    status: "quoted",
    functions: [
      fn("Sangeet", "2027-02-12", "The Claridges, Delhi", "19:00", [], { date_tentative: true }),
      fn("Wedding", "2027-02-13", "The Oberoi, Delhi", "18:00", [], { date_tentative: true }),
      fn("Reception", null, "Venue to be confirmed", null),
    ],
    contacts: [{ name: "Ritu Khanna", phone: "+919812300051", relation: "Groom's mother" }],
  },
  {
    client: 5,
    title: "Tanvi & Nikhil wedding",
    total: 520000,
    advance: 150000,
    functions: [
      fn("Haldi", "2027-02-05", "Fateh Garh, Udaipur", "10:30", [1, 4]),
      fn("Sangeet", "2027-02-05", "Fateh Garh, Udaipur", "20:00", [0, 2]),
      fn("Wedding", "2027-02-06", "Taj Lake Palace, Udaipur", "17:30", [0, 1, 2, 3]),
    ],
    contacts: [{ name: "Deepa Gupta", phone: "+919812300061", relation: "Bride's aunt" }],
  },
  {
    client: 6,
    title: "Ananya & Siddharth wedding",
    total: 410000,
    advance: 120000,
    functions: [
      fn("Engagement", "2026-11-15", "The Imperial, Delhi", "18:00", [0, 2, 4]),
      fn("Mehendi", "2026-12-19", "Rao residence, Golf Links, Delhi", "15:00", [1]),
      fn("Wedding", "2026-12-20", "ITC Maurya, Delhi", "19:00", [0, 1, 2]),
    ],
    contacts: [
      { name: "Lakshmi Rao", phone: "+919812300071", relation: "Bride's mother" },
      { name: "Arvind Rao", phone: "+919812300072", relation: "Bride's father" },
    ],
  },
  {
    client: 7,
    title: "Kavya & Aman wedding",
    total: 275000,
    advance: 50000,
    status: "quoted",
    functions: [fn("Wedding", "2027-02-20", "Jai Mahal Palace, Jaipur", "18:30", [], { date_tentative: true })],
    contacts: [{ name: "Suresh Jain", phone: "+919812300081", relation: "Bride's father" }],
  },
];

async function seed(ctx) {
  const stamp = Date.now();
  const email = `demo.aangan.${stamp}@example.com`;
  const password = `slate-demo-${Math.random().toString(36).slice(2, 10)}-${stamp % 10000}`;

  await ctx.request.get(`${BASE}/api/v1/auth/me`); // sets the CSRF cookie
  await api(ctx, "POST", "/api/v1/auth/register", {
    email,
    password,
    full_name: "Rahul Sharma",
    studio_name: "Aangan Studios",
  });
  const token = await waitForSignupToken(ctx, email);
  await api(ctx, "POST", "/api/v1/auth/register/confirm", { token });
  let me = await api(ctx, "GET", "/api/v1/auth/me");
  if (!me.active_studio) await api(ctx, "POST", "/api/v1/studios", { name: "Aangan Studios" });
  await api(ctx, "PATCH", "/api/v1/studios/current", { city: "Jaipur" }).catch(() => {});
  await api(ctx, "POST", "/api/v1/studios/current/onboarding/complete").catch(() => {});

  const crew = [];
  for (const [i, c] of CREW.entries()) {
    crew.push(
      await api(ctx, "POST", "/api/v1/crew", {
        name: c.name,
        role: c.role,
        phone: `+9198765400${String(i + 10)}`,
        daily_rate_paise: rupees(c.rate),
      }),
    );
  }

  await api(ctx, "POST", "/api/v1/packages", {
    name: "Royal wedding package",
    description: "Candid and traditional photography with films for a four-day wedding.",
    price_paise: rupees(450000),
    services: [
      { name: "Candid photographer", count: 2 },
      { name: "Traditional photographer", count: 1 },
      { name: "Cinematographer", count: 1 },
    ],
    deliverables: [
      { name: "Edited photos", count: 800 },
      { name: "Premium album (40 sheets)", count: 2 },
      { name: "Wedding film (8–10 min)", count: 1 },
    ],
    complimentary: [{ name: "Pre-wedding shoot", count: 1 }],
    add_ons: [
      { name: "Drone coverage", price_paise: rupees(25000), quantity: 1, unit: "day", included: false },
      { name: "Same-day highlights reel", price_paise: rupees(18000), quantity: 1, included: false },
    ],
  });

  const clients = [];
  for (const [i, c] of CLIENTS.entries()) {
    clients.push(
      await api(ctx, "POST", "/api/v1/clients", {
        full_name: c.name,
        city: c.city,
        phone: `+9198290011${String(i + 10)}`,
        email: `${c.name.split(" ")[0].toLowerCase()}.${stamp}@example.com`,
      }),
    );
  }

  const orders = [];
  for (const b of BOOKINGS) {
    orders.push(
      await api(ctx, "POST", "/api/v1/bookings", {
        client_id: clients[b.client].id,
        title: b.title,
        status: b.status ?? "confirmed",
        total_amount_paise: rupees(b.total),
        advance_paise: rupees(b.advance),
        advance_method: "upi",
        acknowledge_clashes: true,
        package_name: "Royal wedding package",
        contacts: b.contacts,
        functions: b.functions.map((f) => ({
          name: f.name,
          event_date: f.event_date,
          venue: f.venue,
          start_time: f.start_time,
          date_tentative: Boolean(f.date_tentative),
          crew_ids: f.crew.map((i) => crew[i].id),
          staff_ids: [],
          acknowledge_clashes: true,
        })),
      }),
    );
  }

  // Letterhead: GST needs a state. Fictional GSTIN and address.
  const profiles = await api(ctx, "GET", "/api/v1/billing/profiles");
  const profile = profiles[0];
  const letterhead = {
    name: "Aangan Studios",
    address: "14 Civil Lines, Jaipur, Rajasthan 302006",
    phone: "+919829001100",
    email: `hello.${stamp}@example.com`,
    gstin: "08ABCDE1234F1Z5",
    state_code: "08",
    default_gst_rate: 18,
    default_tax_mode: "exclusive",
    invoice_prefix: "AS/26-27/",
    receipt_prefix: "RC/",
    next_invoice_number: 41,
    next_receipt_number: 63,
    is_default: true,
  };
  if (profile) await api(ctx, "PUT", `/api/v1/billing/profiles/${profile.id}`, { ...profile, ...letterhead });
  else await api(ctx, "POST", "/api/v1/billing/profiles", letterhead);

  // Fills a built quotation like a studio would: what's included at every program, deliverables, add-ons.
  const SERVICES = {
    Haldi: [{ name: "Candid Photographer", count: 1 }, { name: "Traditional Photographer", count: 1 }],
    Mehendi: [{ name: "Candid Photographer", count: 1 }, { name: "Cinematographer", count: 1 }],
    Sangeet: [{ name: "Candid Photographer", count: 2 }, { name: "Cinematographer", count: 1 }],
    Wedding: [
      { name: "Candid Photographer", count: 2 },
      { name: "Traditional Photographer", count: 1 },
      { name: "Cinematographer", count: 2 },
      { name: "Drone", count: 1 },
    ],
    Reception: [{ name: "Candid Photographer", count: 2 }, { name: "Cinematographer", count: 1 }],
  };
  async function fillQuote(id, bride, groom) {
    const q = await api(ctx, "GET", `/api/v1/billing/quotations/${id}`);
    const content = {
      ...q.content,
      bride_name: bride,
      groom_name: groom,
      programs: q.content.programs.map((pr) => ({
        ...pr,
        services: SERVICES[pr.name] ?? [{ name: "Candid Photographer", count: 1 }],
      })),
      deliverables: [
        { name: "Edited photos (approx. 800)", count: 1 },
        { name: "Premium album, 40 sheets", count: 2 },
        { name: "Full program highlights (approx. 7-8 min)", count: 1 },
        { name: "Instagram reels", count: 4 },
      ],
      complimentary: [{ name: "Pre-wedding shoot", count: 1 }],
      add_ons: [
        { name: "Extra album sheets", price_paise: rupees(1500), quantity: 10, unit: "sheet", included: false },
        { name: "Same-day highlights", price_paise: rupees(18000), quantity: 1, included: true },
      ],
      discount_mode: "percent",
      discount_percent: 5,
    };
    await api(ctx, "PUT", `/api/v1/billing/quotations/${id}/draft`, { content });
  }

  // A sent quotation (first booking) and a filled draft for the Query, which the maker opens on.
  const quote = await api(ctx, "POST", "/api/v1/billing/quotations/build", { order_id: orders[0].id });
  await fillQuote(quote.id, "Aditi", "Rohan");
  await api(ctx, "POST", `/api/v1/billing/quotations/${quote.id}/sent`).catch((e) =>
    console.warn("quotation not marked sent:", e.message),
  );
  const draft = await api(ctx, "POST", "/api/v1/billing/quotations/build", { order_id: orders[4].id });
  await fillQuote(draft.id, "Riya", "Dev");

  const invoice = await api(ctx, "POST", "/api/v1/billing/invoices", {
    client_id: clients[1].id,
    order_id: orders[1].id,
    issue_date: "2026-11-10",
    due_date: "2026-12-31",
    tax_mode: "exclusive",
    place_of_supply: "08",
    lines: [
      { description: "Wedding photography and films, 4 functions", quantity: 1, unit_price_paise: rupees(525000), gst_rate: 18, sac_code: "998383" },
      { description: "Premium album, 40 sheets", quantity: 2, unit_price_paise: rupees(35000), gst_rate: 18, sac_code: "998383" },
      { description: "Drone coverage", quantity: 1, unit_price_paise: rupees(30000), gst_rate: 18, sac_code: "998383" },
    ],
  });
  await api(ctx, "POST", "/api/v1/billing/payments", {
    amount_paise: rupees(250000),
    method: "bank_transfer",
    paid_on: "2026-11-12",
    invoice_id: invoice.id,
    client_id: clients[1].id,
    reference: "NEFT 4471",
  });

  const creds = {
    note: "Local demo studio for marketing screenshots only (fictional data, no photos). Test credentials for localhost.",
    email,
    password,
    bookingId: orders[0].id,
    quotationId: draft.id,
    queryBookingId: orders[4].id,
    sentQuotationId: quote.id,
    invoiceId: invoice.id,
  };
  fs.writeFileSync(CREDS, `${JSON.stringify(creds, null, 2)}\n`);
  return creds;
}

/* ---------------- Capture ---------------- */

const HIDE = `
  nextjs-portal, [data-nextjs-toast], [data-sonner-toaster], #__next-build-watcher { display: none !important; }
  *, *::before, *::after { caret-color: transparent !important; }
`;

const FORBIDDEN = /^\/(g|guest|p)\/|tab=(photos|gallery|selection|people|insights)|\/poster/i;

async function shoot(page, route, file, { prepare } = {}) {
  if (FORBIDDEN.test(route)) throw new Error(`Refusing to open ${route}: may show photos`);
  await page.goto(`${BASE}${route}`, { waitUntil: "networkidle" });
  await page.addStyleTag({ content: HIDE });
  await page.evaluate(() => document.fonts.ready);
  if (prepare) await prepare(page);
  await page.waitForTimeout(600);
  const u = new URL(page.url());
  if (FORBIDDEN.test(u.pathname + u.search)) throw new Error(`Redirected to ${page.url()}`);
  await page.screenshot({ path: path.join(OUT, file) });
  console.log("captured", file);
}

async function main() {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const desktop = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 2,
    reducedMotion: "reduce",
    locale: "en-IN",
    timezoneId: "Asia/Kolkata",
  });

  let creds;
  if (REUSE) {
    creds = JSON.parse(fs.readFileSync(CREDS, "utf8"));
    await desktop.request.get(`${BASE}/api/v1/auth/me`);
    await api(desktop, "POST", "/api/v1/auth/login", { email: creds.email, password: creds.password });
  } else {
    creds = await seed(desktop);
  }

  const page = await desktop.newPage();
  await shoot(page, "/dashboard", "dashboard.png");
  await shoot(page, "/bookings", "bookings.png");
  await shoot(page, `/bookings/${creds.bookingId}`, "booking-detail.png");
  await shoot(page, "/calendar", "calendar.png", {
    prepare: async (p) => {
      // Page forward to December 2026, the month with the most functions.
      const next = p.getByRole("button", { name: /next month/i });
      await next.first().click();
      await p.waitForLoadState("networkidle");
    },
  });
  await shoot(page, `/bookings/${creds.queryBookingId}?tab=quotation`, "quotation.png", {
    prepare: async (p) => {
      await p.getByRole("button", { name: /Open quotation maker|Make quotation/ }).first().click();
      await p.getByRole("dialog", { name: "Quotation maker" }).waitFor();
      await p.waitForLoadState("networkidle");
    },
  });
  await shoot(page, `/billing/invoices/${creds.invoiceId}`, "invoice.png");
  await shoot(page, "/crew", "crew.png");
  await shoot(page, "/clients", "clients.png");

  // Phone: same session cookies in a phone-sized context.
  const phone = await browser.newContext({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 3,
    isMobile: true,
    hasTouch: true,
    reducedMotion: "reduce",
    locale: "en-IN",
    timezoneId: "Asia/Kolkata",
    storageState: await desktop.storageState(),
  });
  const p2 = await phone.newPage();
  await shoot(p2, "/today", "today-phone.png");
  await shoot(p2, `/bookings/${creds.bookingId}`, "booking-phone.png");

  await browser.close();
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
