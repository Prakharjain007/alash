"use client";

import { Download, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { Field } from "@/components/shared/form-layout";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useMe } from "@/features/auth/me-context";
import { BusinessExport } from "@/features/studio/business-export";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

/** Data rights (DPDP): download everything, delete the studio, delete your own account. */
export default function DataPage() {
  const me = useMe();
  const router = useRouter();
  const studio = me.active_studio;
  const owner = studio?.role === "owner";
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);

  async function deleteStudio() {
    setBusy(true);
    try {
      await call(api.POST("/api/v1/privacy/delete-studio", { body: { confirm_name: confirm } }));
      toast.success("Studio deleted");
      router.replace("/onboarding");
      router.refresh();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't delete the studio.");
    } finally {
      setBusy(false);
    }
  }
  async function deleteAccount() {
    if (!window.confirm("Delete your account? You'll be signed out and this can't be undone.")) return;
    setBusy(true);
    try {
      await call(api.POST("/api/v1/privacy/delete-account"));
      router.replace("/login");
      router.refresh();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't delete your account.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Data and privacy"
        description="Download a copy of your studio's records, or delete them. Guest selfies are never stored, and faceprints are deleted when an event expires."
      />
      {owner ? (
        <Section icon={Download} id="export" title="Download your data">
          <Panel className="space-y-4">
            <p className="text-ink-soft text-sm">
              A ZIP of clients, bookings, crew, invoices, payments, expenses and galleries as spreadsheets.
              Photos stay in your Google Drive.
            </p>
            <a className={cn(buttonVariants({ variant: "outline" }))} href="/api/v1/privacy/export" download>
              Download ZIP
            </a>
          </Panel>
          <Panel className="space-y-2">
            <h3 className="text-subsection text-ink font-semibold">Business data for Excel</h3>
            <BusinessExport />
          </Panel>
        </Section>
      ) : null}

      <Section icon={Trash2} id="danger" title="Delete" description="These actions can't be undone.">
        <div className="border-danger/30 bg-danger-subtle divide-danger/20 divide-y rounded-lg border">
          {owner ? (
            <section aria-labelledby="delete-studio" className="space-y-4 p-5 sm:p-6">
              <div className="space-y-1">
                <h3 id="delete-studio" className="text-danger text-subsection font-semibold">
                  Delete this studio
                </h3>
                <p className="text-ink-soft text-sm">
                  Removes {studio?.name}, its team access, clients, bookings, billing, galleries, guests and
                  faceprints from our systems. Originals in your Google Drive are not touched.
                </p>
              </div>
              <Field
                label="Type the studio name to confirm"
                required
                htmlFor="confirm-name"
                className="max-w-sm"
              >
                <Input
                  id="confirm-name"
                  value={confirm}
                  autoComplete="off"
                  onChange={(e) => setConfirm(e.target.value)}
                />
              </Field>
              <Button
                variant="destructive"
                disabled={busy || confirm.trim() !== studio?.name}
                onClick={deleteStudio}
              >
                Delete studio permanently
              </Button>
            </section>
          ) : null}
          <section aria-labelledby="delete-account" className="space-y-4 p-5 sm:p-6">
            <div className="space-y-1">
              <h3 id="delete-account" className="text-danger text-subsection font-semibold">
                Delete my account
              </h3>
              <p className="text-ink-soft text-sm">
                {owner
                  ? "Studio owners delete the studio first (or hand it over) before deleting their account."
                  : "Removes your login. The studio keeps the work records you created."}
              </p>
            </div>
            <Button variant="destructive" disabled={busy || owner} onClick={deleteAccount}>
              Delete my account
            </Button>
          </section>
        </div>
      </Section>
    </>
  );
}
