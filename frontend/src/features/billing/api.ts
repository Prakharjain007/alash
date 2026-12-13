"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

export const billingKeys = {
  all: ["billing"] as const,
  lock: ["billing", "lock"] as const,
  settings: ["billing", "settings"] as const,
  profiles: ["billing", "profiles"] as const,
  terms: ["billing", "terms"] as const,
  states: ["billing", "states"] as const,
  summary: (start: string, end: string) => ["billing", "summary", start, end] as const,
  trends: (months: number) => ["billing", "trends", months] as const,
  invoices: (f: object) => ["billing", "invoices", f] as const,
  invoice: (id: string) => ["billing", "invoice", id] as const,
  revisions: (id: string) => ["billing", "revisions", id] as const,
  payments: (f: object) => ["billing", "payments", f] as const,
  expenses: (f: object) => ["billing", "expenses", f] as const,
  quotations: (f: object) => ["billing", "quotations", f] as const,
  ledger: (clientId: string) => ["billing", "ledger", clientId] as const,
  shares: (type: string, id: string) => ["billing", "shares", type, id] as const,
};

/** Refresh everything money-related after a change (lists, ledgers, booking balances). */
export function useRefreshBilling() {
  const qc = useQueryClient();
  return () => {
    void qc.invalidateQueries({ queryKey: billingKeys.all });
    void qc.invalidateQueries({ queryKey: ["booking"] });
    void qc.invalidateQueries({ queryKey: ["bookings"] });
    void qc.invalidateQueries({ queryKey: ["reports"] });
  };
}

export function useLockStatus(enabled = true) {
  return useQuery({
    queryKey: billingKeys.lock,
    queryFn: () => call(api.GET("/api/v1/billing/lock")),
    enabled,
  });
}

export function useBillingSettings() {
  return useQuery({
    queryKey: billingKeys.settings,
    queryFn: () => call(api.GET("/api/v1/billing/settings")),
  });
}

export function useSaveBillingSettings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: S["BillingSettingsIn"]) => call(api.PUT("/api/v1/billing/settings", { body })),
    onSuccess: (data) => qc.setQueryData(billingKeys.settings, data),
  });
}

export function useStates() {
  return useQuery({
    queryKey: billingKeys.states,
    queryFn: () => call(api.GET("/api/v1/billing/states")),
    staleTime: Infinity,
  });
}

export function useProfiles() {
  return useQuery({
    queryKey: billingKeys.profiles,
    queryFn: () => call(api.GET("/api/v1/billing/profiles")),
  });
}

/** The studio's terms library (named terms and conditions a quotation picks from), in order. */
export function useTermsLibrary(enabled = true) {
  return useQuery({
    queryKey: billingKeys.terms,
    queryFn: () => call(api.GET("/api/v1/billing/terms")),
    enabled,
  });
}

export function useSaveTerms() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: S["TermsSnippetIn"] & { id?: string }) =>
      id
        ? call(api.PUT("/api/v1/billing/terms/{snippet_id}", { params: { path: { snippet_id: id } }, body }))
        : call(api.POST("/api/v1/billing/terms", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: billingKeys.terms }),
  });
}

export function useDeleteTerms() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      call(api.DELETE("/api/v1/billing/terms/{snippet_id}", { params: { path: { snippet_id: id } } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: billingKeys.terms }),
  });
}

export function useReorderTerms() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (ids: string[]) => call(api.PUT("/api/v1/billing/terms/order", { body: { ids } })),
    onSuccess: (data) => qc.setQueryData(billingKeys.terms, data),
    onError: () => qc.invalidateQueries({ queryKey: billingKeys.terms }),
  });
}

/** `ids` with the item at `index` moved one place up (-1) or down (+1). */
export function moveItem<T>(ids: readonly T[], index: number, step: -1 | 1): T[] {
  const to = index + step;
  if (index < 0 || to < 0 || to >= ids.length) return [...ids];
  const next = [...ids];
  [next[index], next[to]] = [next[to], next[index]];
  return next;
}

export function useSummary(start: string, end: string, enabled = true) {
  return useQuery({
    queryKey: billingKeys.summary(start, end),
    queryFn: () => call(api.GET("/api/v1/billing/summary", { params: { query: { start, end } } })),
    enabled,
  });
}

/** Invoiced, received and spent per month for the last `months` months. */
export function useTrends(months: number, enabled = true) {
  return useQuery({
    queryKey: billingKeys.trends(months),
    queryFn: () => call(api.GET("/api/v1/billing/trends", { params: { query: { months } } })),
    enabled,
  });
}

/** Optional ISO date range (inclusive) shared by the billing lists. */
type Range = { start?: string; end?: string };

export type InvoiceFilters = Range & {
  client_id?: string;
  order_id?: string;
  q?: string;
  offset?: number;
  /** Page size, 25 by default; the API allows up to 100. */
  limit?: number;
};

export function useInvoices(f: InvoiceFilters, enabled = true) {
  return useQuery({
    queryKey: billingKeys.invoices(f),
    queryFn: () =>
      call(
        api.GET("/api/v1/billing/invoices", {
          params: { query: { ...f, q: f.q || undefined, limit: f.limit ?? 25, offset: f.offset ?? 0 } },
        }),
      ),
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useInvoice(id: string) {
  return useQuery({
    queryKey: billingKeys.invoice(id),
    queryFn: () =>
      call(api.GET("/api/v1/billing/invoices/{invoice_id}", { params: { path: { invoice_id: id } } })),
  });
}

export function useRevisions(id: string) {
  return useQuery({
    queryKey: billingKeys.revisions(id),
    queryFn: () =>
      call(
        api.GET("/api/v1/billing/invoices/{invoice_id}/revisions", { params: { path: { invoice_id: id } } }),
      ),
  });
}

export type PaymentFilters = Range & {
  client_id?: string;
  order_id?: string;
  invoice_id?: string;
  /** Only active payments not yet counted towards an invoice. */
  unlinked?: boolean;
  offset?: number;
};

/** Count a payment towards an invoice (or pass null to take it off). */
export function useLinkPayment() {
  const refresh = useRefreshBilling();
  return useMutation({
    mutationFn: ({ paymentId, invoiceId }: { paymentId: string; invoiceId: string | null }) =>
      call(
        api.POST("/api/v1/billing/payments/{payment_id}/link", {
          params: { path: { payment_id: paymentId } },
          body: { invoice_id: invoiceId },
        }),
      ),
    onSuccess: refresh,
  });
}

export function usePayments(f: PaymentFilters, enabled = true) {
  return useQuery({
    queryKey: billingKeys.payments(f),
    queryFn: () =>
      call(
        api.GET("/api/v1/billing/payments", {
          params: { query: { ...f, limit: 50, offset: f.offset ?? 0 } },
        }),
      ),
    placeholderData: keepPreviousData,
    enabled,
  });
}

export type ExpenseFilters = Range & { order_id?: string; offset?: number };

export function useSuppliers(enabled = true) {
  return useQuery({
    queryKey: ["billing", "suppliers"],
    queryFn: () => call(api.GET("/api/v1/billing/suppliers")),
    enabled,
  });
}

export function useExpenses(f: ExpenseFilters, enabled = true) {
  return useQuery({
    queryKey: billingKeys.expenses(f),
    queryFn: () =>
      call(
        api.GET("/api/v1/billing/expenses", {
          params: { query: { ...f, limit: 50, offset: f.offset ?? 0 } },
        }),
      ),
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useQuotations(f: { client_id?: string; order_id?: string }, enabled = true) {
  return useQuery({
    queryKey: billingKeys.quotations(f),
    queryFn: () => call(api.GET("/api/v1/billing/quotations", { params: { query: f } })),
    enabled,
  });
}

export function useQuotation(id: string | undefined) {
  return useQuery({
    queryKey: ["billing", "quotation", id],
    queryFn: () =>
      call(api.GET("/api/v1/billing/quotations/{quotation_id}", { params: { path: { quotation_id: id! } } })),
    enabled: Boolean(id),
  });
}

export function useLedger(clientId: string, enabled = true) {
  return useQuery({
    queryKey: billingKeys.ledger(clientId),
    queryFn: () =>
      call(
        api.GET("/api/v1/billing/clients/{client_id}/ledger", { params: { path: { client_id: clientId } } }),
      ),
    enabled,
  });
}

export function useRecordPayment() {
  const refresh = useRefreshBilling();
  return useMutation({
    mutationFn: (body: S["PaymentIn"]) => call(api.POST("/api/v1/billing/payments", { body })),
    onSuccess: refresh,
  });
}

/** Uploads a PDF straight to storage with a signed URL and returns its key. */
export const QUOTE_FILE_ACCEPT = "application/pdf,image/jpeg,image/png";
const QUOTE_FILE_TYPES = ["application/pdf", "image/jpeg", "image/png"] as const;
type QuoteFileType = (typeof QUOTE_FILE_TYPES)[number];

/** Why a file can't be a quotation, or null when it can (PDF, JPG or PNG under 10 MB). */
export function quoteFileError(file: File): string | null {
  if (!QUOTE_FILE_TYPES.includes(file.type as QuoteFileType)) return "Use a PDF, JPG or PNG file.";
  if (file.size > 10 * 1024 * 1024) return "The file must be under 10 MB.";
  return null;
}

/** Uploads a quotation file straight to storage and returns its key. */
export async function uploadQuotationFile(file: File): Promise<string> {
  const ticket = await call(
    api.POST("/api/v1/billing/quotations/upload", {
      body: { size_bytes: file.size, content_type: file.type as QuoteFileType },
    }),
  );
  const put = await fetch(ticket.upload_url, { method: ticket.method, headers: ticket.headers, body: file });
  if (!put.ok) throw new Error("upload failed");
  return ticket.key;
}

function useQuoteMutation<TArgs>(fn: (args: TArgs) => Promise<S["QuotationOut"]>) {
  const refresh = useRefreshBilling();
  return useMutation({ mutationFn: fn, onSuccess: () => refresh() });
}

/**
 * Starts the quotation maker for a booking (or opens its draft). With `copyFrom`, it starts from
 * another quotation's items, price, add-ons, notes, terms and layout.
 */
export function useBuildQuotation() {
  return useQuoteMutation((args: string | { orderId: string; copyFrom?: string | null }) => {
    const { orderId, copyFrom } = typeof args === "string" ? { orderId: args, copyFrom: null } : args;
    return call(
      api.POST("/api/v1/billing/quotations/build", {
        body: { order_id: orderId, copy_from: copyFrom || null },
      }),
    );
  });
}

export function useSaveQuoteDraft(quotationId: string) {
  return useQuoteMutation((content: S["QuoteContent"]) =>
    call(
      api.PUT("/api/v1/billing/quotations/{quotation_id}/draft", {
        params: { path: { quotation_id: quotationId } },
        body: { content },
      }),
    ),
  );
}

export function useReviseQuotation(quotationId: string) {
  return useQuoteMutation((note: string | null) =>
    call(
      api.POST("/api/v1/billing/quotations/{quotation_id}/revise", {
        params: { path: { quotation_id: quotationId } },
        body: { refresh_from_booking: true, note, keep_draft: false },
      }),
    ),
  );
}

/** Keeps the current draft as a version of its own (named) and continues editing in a copy. */
export function useKeepQuoteDraft(quotationId: string) {
  return useQuoteMutation((note: string | null) =>
    call(
      api.POST("/api/v1/billing/quotations/{quotation_id}/revise", {
        params: { path: { quotation_id: quotationId } },
        body: { refresh_from_booking: false, note, keep_draft: true },
      }),
    ),
  );
}

export function useMarkQuoteSent(quotationId: string) {
  return useQuoteMutation(() =>
    call(
      api.POST("/api/v1/billing/quotations/{quotation_id}/sent", {
        params: { path: { quotation_id: quotationId } },
      }),
    ),
  );
}

/** The studio's final step: fix a sent version (usually the one the family accepted) as agreed. */
export function useAgreeQuotation(quotationId: string) {
  return useQuoteMutation((version: number) =>
    call(
      api.POST("/api/v1/billing/quotations/{quotation_id}/agree", {
        params: { path: { quotation_id: quotationId } },
        body: { version },
      }),
    ),
  );
}

/** Copies a quotation into another booking as a new draft; returns the target's quotation. */
export function useDuplicateQuotation(quotationId: string) {
  return useQuoteMutation((orderId: string) =>
    call(
      api.POST("/api/v1/billing/quotations/{quotation_id}/duplicate", {
        params: { path: { quotation_id: quotationId } },
        body: { order_id: orderId },
      }),
    ),
  );
}

/** Moves the sent quotation's "valid until" date (also after it expired). */
export function useExtendQuotation(quotationId: string) {
  return useQuoteMutation((validUntil: string) =>
    call(
      api.POST("/api/v1/billing/quotations/{quotation_id}/extend", {
        params: { path: { quotation_id: quotationId } },
        body: { valid_until: validUntil },
      }),
    ),
  );
}

/** A WhatsApp reminder about the quotation's validity, for the studio to send itself. */
export function useQuoteExpiryReminder(quotationId: string) {
  return useMutation({
    mutationFn: () =>
      call(
        api.POST("/api/v1/billing/quotations/{quotation_id}/expiry-reminder", {
          params: { path: { quotation_id: quotationId } },
        }),
      ),
  });
}

export function useQuoteInvoiceLines(quotationId: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: ["billing", "quotation-lines", quotationId],
    queryFn: () =>
      call(
        api.GET("/api/v1/billing/quotations/{quotation_id}/invoice-lines", {
          params: { path: { quotation_id: quotationId! } },
        }),
      ),
    enabled: Boolean(quotationId) && enabled,
  });
}

export const METHOD_LABELS: Record<S["PaymentMethod"], string> = {
  cash: "Cash",
  upi: "UPI",
  bank_transfer: "Bank transfer",
  card: "Card",
  cheque: "Cheque",
  other: "Other",
};

export const CATEGORY_LABELS: Record<S["ExpenseCategory"], string> = {
  crew: "Crew payment",
  team: "Team payment",
  travel: "Travel",
  food: "Food",
  equipment: "Equipment rental",
  printing: "Printing and albums",
  office: "Office",
  rent: "Rent",
  software: "Software",
  marketing: "Marketing",
  other: "Other",
};

/** An expense's or overhead's category as people read it: the studio's own name, else ours. */
export function categoryLabel(item: {
  category: S["ExpenseCategory"];
  custom_category_name?: string | null;
}): string {
  return item.custom_category_name || CATEGORY_LABELS[item.category];
}

/** The category picker's value: a built-in key, or "custom:<id>" for one of the studio's own. */
export function categoryValue(item: {
  category: S["ExpenseCategory"];
  custom_category_id?: string | null;
}): string {
  return item.custom_category_id ? `custom:${item.custom_category_id}` : item.category;
}

/** Splits a picker value back into what the API takes. */
export function categoryFields(value: string): {
  category: S["ExpenseCategory"];
  custom_category_id: string | null;
} {
  if (value.startsWith("custom:")) return { category: "other", custom_category_id: value.slice(7) };
  return { category: value as S["ExpenseCategory"], custom_category_id: null };
}

export function useExpenseCategories(enabled = true) {
  return useQuery({
    queryKey: ["billing", "expense-categories"],
    queryFn: () => call(api.GET("/api/v1/billing/expense-categories")),
    enabled,
  });
}

export function useOverheads(enabled = true) {
  return useQuery({
    queryKey: ["billing", "overheads"],
    queryFn: () => call(api.GET("/api/v1/billing/overheads")),
    enabled,
  });
}

export const PAYMENT_STATE_LABELS: Record<S["InvoiceSummary"]["payment_state"], string> = {
  unpaid: "Unpaid",
  partial: "Part paid",
  paid: "Paid",
  credited: "Credited",
  cancelled: "Cancelled",
};
