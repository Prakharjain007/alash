"use client";

import { useEffect, useState } from "react";
import { z } from "zod";
import { percentToAmount, quoteTotals } from "@/features/billing/quote-totals";
import { formatPaise } from "@/lib/format";
import styles from "./makers.module.css";

const formats = ["Signature", "Field Notes", "Studio Grid", "After Hours", "Botanical"] as const;
const blankLine = { functionName: "", date: "", service: "", details: "", quantity: 1, price: 0, gst: 0 };
const identity = {
  business: "",
  phone: "",
  address: "",
  gstin: "",
  upi: "",
  client: "",
  clientPhone: "",
  reference: "",
  issued: "",
};
const identityLabels = [
  "Studio name",
  "Studio phone",
  "Studio address",
  "GSTIN",
  "UPI ID",
  "Client name",
  "Client phone",
  "Quote number",
  "Issue date",
];
const lineLabels = ["Function", "Date", "Service", "Inclusions", "Quantity", "Unit price (₹)", "GST"];
const paise = (amount: number) => Math.round(amount * 100);

function priceLines<T extends typeof blankLine>(items: T[], subtotal: number, deduction: number) {
  let allocated = 0;
  let cumulative = 0;
  return items.map((line) => {
    const amount = paise(line.price) * line.quantity;
    cumulative += amount;
    const target = subtotal ? Math.round((cumulative / subtotal) * deduction) : 0;
    const share = target - allocated;
    allocated = target;
    return {
      line,
      amount,
      ...quoteTotals({
        packagePaise: amount,
        discountPaise: share,
        addOnsPaise: 0,
        gstRate: line.gst,
        taxMode: "exclusive",
      }),
    };
  });
}

const draftSchema = z.object({
  info: z.object(
    Object.fromEntries(Object.keys(identity).map((key) => [key, z.string()])) as {
      [K in keyof typeof identity]: z.ZodString;
    },
  ),
  lines: z
    .array(
      z.object({
        id: z.number().int(),
        functionName: z.string(),
        date: z.string(),
        service: z.string(),
        details: z.string(),
        quantity: z.number(),
        price: z.number(),
        gst: z.number(),
      }),
    )
    .min(1),
  nextId: z.number().int(),
  discount: z.number(),
  advance: z.number(),
  terms: z.string(),
  design: z.number().int().min(0).max(4),
});

export function QuoteMaker({ draftId = "public" }: { draftId?: string }) {
  const storageKey = "slate-quotation-draft:" + draftId;
  const [ready, setReady] = useState(false);
  const [info, setInfo] = useState(identity);
  const [lines, setLines] = useState([{ ...blankLine, id: 0 }]);
  const [nextId, setNextId] = useState(1);
  const [discount, setDiscount] = useState(0);
  const [advance, setAdvance] = useState(30);
  const [terms, setTerms] = useState("");
  const [design, setDesign] = useState(0);

  useEffect(() => {
    function restore() {
      try {
        const stored = draftSchema.safeParse(JSON.parse(localStorage.getItem(storageKey) ?? "null"));
        if (stored.success) {
          const saved = stored.data;
          setInfo(saved.info);
          setLines(saved.lines);
          setNextId(saved.nextId);
          setDiscount(saved.discount);
          setAdvance(saved.advance);
          setTerms(saved.terms);
          setDesign(saved.design);
        }
      } catch {
        // The quotation remains usable without storage.
      }
      setReady(true);
    }
    restore();
  }, [storageKey]);

  useEffect(() => {
    if (!ready) return;
    try {
      localStorage.setItem(
        storageKey,
        JSON.stringify({ info, lines, nextId, discount, advance, terms, design }),
      );
    } catch {
      /* The current draft is still available in the editor. */
    }
  }, [ready, storageKey, info, lines, nextId, discount, advance, terms, design]);

  function resetDraft() {
    setInfo(identity);
    setLines([{ ...blankLine, id: 0 }]);
    setNextId(1);
    setDiscount(0);
    setAdvance(30);
    setTerms("");
    setDesign(0);
  }

  const items = lines.filter((line) => line.service.trim());
  const subtotal = items.reduce((sum, line) => sum + paise(line.price) * line.quantity, 0);
  const deduction = Math.min(subtotal, paise(discount));
  const priced = priceLines(items, subtotal, deduction);
  const gst = priced.reduce((sum, item) => sum + item.gstPaise, 0);
  const total = subtotal - deduction + gst;
  const deposit = percentToAmount(total, advance);

  return (
    <div className={styles.workspace}>
      <nav className={styles.mobilePreviewNav} aria-label="Builder navigation">
        <a href="#quotation-preview-editor">Edit</a>
        <a href="#quotation-design">Design</a>
        <a href="#quotation-preview">Preview</a>
      </nav>
      <form
        id="quotation-preview-editor"
        className={styles.editor}
        onSubmit={(event) => {
          event.preventDefault();
          window.print();
        }}
      >
        <div className={styles.row}>
          <p>Draft changes stay in this browser.</p>
          <a className="hidden lg:inline" href="#quotation-design">
            Choose a design
          </a>
          <button
            type="button"
            onClick={() => {
              if (window.confirm("Discard this quotation draft?")) resetDraft();
            }}
          >
            Start over
          </button>
        </div>
        <fieldset>
          <legend>Studio and client</legend>
          <div className={styles.fields}>
            {(["business", "client"] as const).map((key) => (
              <label key={key}>
                {key === "business" ? "Studio name" : "Client name"}
                <input
                  required
                  value={info[key]}
                  maxLength={160}
                  onChange={(event) => setInfo({ ...info, [key]: event.target.value })}
                />
              </label>
            ))}
          </div>
          <details>
            <summary>Additional studio and quote details</summary>
            <div className={styles.fields}>
              {(Object.keys(identity) as (keyof typeof identity)[])
                .filter((key) => key !== "business" && key !== "client")
                .map((key) => (
                  <label key={key}>
                    {identityLabels[Object.keys(identity).indexOf(key)]}
                    <input
                      type={
                        key === "issued" ? "date" : key === "phone" || key === "clientPhone" ? "tel" : "text"
                      }
                      value={info[key]}
                      maxLength={key === "gstin" ? 15 : 160}
                      onChange={(event) => setInfo({ ...info, [key]: event.target.value })}
                    />
                  </label>
                ))}
            </div>
          </details>
        </fieldset>
        <fieldset>
          <legend>Services</legend>
          {lines.map((line, index) => (
            <div className={styles.line} key={line.id}>
              <div className={styles.row}>
                <strong>Service {index + 1}</strong>
                <button
                  type="button"
                  disabled={lines.length === 1}
                  onClick={() => setLines(lines.filter((item) => item.id !== line.id))}
                >
                  Remove
                </button>
              </div>
              <div className={styles.fields}>
                {Object.keys(blankLine).map((key, labelIndex) => {
                  const field = key as keyof typeof blankLine;
                  const value = line[field];
                  const update = (input: string) =>
                    setLines(
                      lines.map((item) =>
                        item.id === line.id
                          ? {
                              ...item,
                              [field]: typeof value === "number" ? Math.max(0, Number(input)) : input,
                            }
                          : item,
                      ),
                    );
                  return (
                    <label key={field}>
                      {lineLabels[labelIndex]}
                      {field === "gst" ? (
                        <select value={value} onChange={(event) => update(event.target.value)}>
                          {[0, 5, 12, 18, 28].map((rate) => (
                            <option key={rate} value={rate}>
                              {rate}%
                            </option>
                          ))}
                        </select>
                      ) : (
                        <input
                          required={field === "service"}
                          value={value}
                          type={field === "date" ? "date" : typeof value === "number" ? "number" : "text"}
                          min={field === "quantity" ? 1 : 0}
                          max={field === "quantity" ? 10000 : 100000000}
                          step={field === "price" ? ".01" : undefined}
                          onChange={(event) => update(event.target.value)}
                        />
                      )}
                    </label>
                  );
                })}
              </div>
            </div>
          ))}
          <button
            type="button"
            onClick={() => {
              setLines([...lines, { ...blankLine, id: nextId }]);
              setNextId(nextId + 1);
            }}
          >
            Add service
          </button>
        </fieldset>
        <fieldset>
          <legend>Payment and terms</legend>
          <div className={styles.fields}>
            <label>
              Discount (₹)
              <input
                type="number"
                min={0}
                max={subtotal / 100}
                step=".01"
                value={discount}
                onChange={(event) => setDiscount(Math.max(0, Number(event.target.value)))}
              />
            </label>
            <label>
              Advance (%)
              <input
                type="number"
                min={0}
                max={100}
                value={advance}
                onChange={(event) => setAdvance(Math.min(100, Math.max(0, Number(event.target.value))))}
              />
            </label>
          </div>
          <label>
            Payment dates, delivery and cancellation terms
            <textarea value={terms} onChange={(event) => setTerms(event.target.value)} />
          </label>
        </fieldset>
        <fieldset id="quotation-design">
          <legend>Design</legend>
          <div className={styles.options}>
            {formats.map((name, index) => (
              <label key={name}>
                <input
                  type="radio"
                  name="quote-design"
                  checked={design === index}
                  onChange={() => setDesign(index)}
                />
                {name}
              </label>
            ))}
          </div>
        </fieldset>
        <div className={styles.row}>
          <a href="#quotation-preview">Go to preview</a>
          <button className={styles.primary} type="submit">
            Print / Save PDF
          </button>
        </div>
      </form>
      <article
        id="quotation-preview"
        data-design={design}
        className={styles.quotePreview}
        aria-label="Quotation preview"
      >
        <header>
          <p>{info.business || "Your studio"}</p>
          <h2>Quotation</h2>
          <p>{[info.reference, info.issued].filter(Boolean).join(" · ")}</p>
          <address>
            {[info.address, info.phone, info.gstin && `GSTIN ${info.gstin}`].filter(Boolean).join(" · ")}
          </address>
        </header>
        <p>
          <strong>Prepared for</strong> {info.client || "Client name"} {info.clientPhone}
        </p>
        <table>
          <thead>
            <tr>
              <th>Function and service</th>
              <th>Qty</th>
              <th>Rate</th>
              <th>GST</th>
              <th>Amount</th>
            </tr>
          </thead>
          <tbody>
            {priced.map(({ line, amount }) => (
              <tr key={line.id}>
                <td>
                  <small>{[line.functionName, line.date].filter(Boolean).join(" · ")}</small>
                  <strong>{line.service}</strong>
                  <small>{line.details}</small>
                </td>
                <td>{line.quantity}</td>
                <td>{formatPaise(paise(line.price))}</td>
                <td>{line.gst}%</td>
                <td>{formatPaise(amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <dl>
          {[
            ["Subtotal", subtotal],
            ["Discount", -deduction],
            ["GST", gst],
            ["Total", total],
            ["Advance", deposit],
            ["Balance", total - deposit],
          ].map(([label, amount]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{formatPaise(Number(amount))}</dd>
            </div>
          ))}
        </dl>
        {info.upi && (
          <p>
            <strong>UPI</strong> {info.upi}
          </p>
        )}
        {terms && (
          <section>
            <h3>Terms</h3>
            <p className={styles.terms}>{terms}</p>
          </section>
        )}
      </article>
    </div>
  );
}
