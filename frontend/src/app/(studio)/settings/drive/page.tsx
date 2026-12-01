"use client";

import { FolderTree, HardDrive } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { toast } from "sonner";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import { mediaKeys, useDriveStatus } from "@/features/media/api";
import { StorageBar } from "@/features/media/drive-space";
import { SettingSwitch } from "@/components/shared/setting-row";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

function Drive() {
  const can = useCan();
  const qc = useQueryClient();
  const params = useSearchParams();
  const drive = useDriveStatus();
  if (drive.isPending) return <RowsSkeleton rows={2} />;
  if (drive.isError) return <ErrorState error={drive.error} onRetry={() => drive.refetch()} />;
  const d = drive.data;

  async function run(action: Promise<unknown>, done: string) {
    try {
      await action;
      await qc.invalidateQueries({ queryKey: mediaKeys.drive });
      toast.success(done);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "That didn't work. Try again.");
    }
  }

  const manage = can("media.manage");
  const accounts = d.accounts ?? [];

  return (
    <>
      {params.get("connected") ? (
        <Alert className="border-success/25 bg-success-subtle px-4 py-3">
          <AlertDescription className="text-ink">
            Google Drive is connected. Waiting originals are being saved now.
          </AlertDescription>
        </Alert>
      ) : null}
      {params.get("error") ? (
        <Alert variant="destructive" className="px-4 py-3">
          <AlertDescription>Google Drive wasn&apos;t connected. Try again and allow access.</AlertDescription>
        </Alert>
      ) : null}

      <Section
        icon={HardDrive}
        id="connection"
        title="Connected accounts"
        description="Connect more than one Google account when a Drive fills up. Each booking, and each function folder, can choose where its originals go."
        actions={
          manage && d.configured ? (
            <a
              href="/api/v1/media/drive/connect"
              className={cn(buttonVariants({ variant: accounts.length ? "outline" : "default" }))}
            >
              {accounts.length ? "Connect another Google Drive" : "Connect Google Drive"}
            </a>
          ) : null
        }
      >
        {!d.configured ? (
          <Panel>
            <p className="text-ink-soft text-sm">
              Google Drive isn&apos;t set up for this app yet. Ask the platform administrator.
            </p>
          </Panel>
        ) : accounts.length === 0 ? (
          <Panel>
            <p className="text-ink text-sm font-medium">No Google Drive connected yet.</p>
            <p className="text-ink-soft mt-1 text-sm">
              {d.waiting_photos
                ? `${d.waiting_photos} originals are waiting for Drive.`
                : "Originals are kept until a Drive is connected, then saved there automatically."}
            </p>
          </Panel>
        ) : (
          <Panel flush>
            <ul className="divide-line divide-y" aria-label="Google Drive accounts">
              {accounts.map((a) => (
                <li
                  key={a.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 sm:px-6"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-ink text-sm font-medium">{a.google_email ?? "Google account"}</p>
                      {a.is_default ? <Badge variant="info">Default</Badge> : null}
                      <Badge variant={a.status === "active" ? "success" : "danger"}>
                        {a.status === "active" ? "Connected" : "Needs attention"}
                      </Badge>
                      {a.full ? <Badge variant="warning">Full</Badge> : null}
                    </div>
                    <StorageBar account={a} />
                    {a.status !== "active" && a.last_error ? (
                      <p role="alert" className="text-danger text-sm">
                        {a.last_error}
                      </p>
                    ) : null}
                  </div>
                  {manage ? (
                    <div className="flex flex-wrap gap-2">
                      {!a.is_default ? (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            run(
                              call(
                                api.PATCH("/api/v1/media/drive/accounts/{connection_id}", {
                                  params: { path: { connection_id: a.id } },
                                  body: { is_default: true },
                                }),
                              ),
                              `${a.google_email ?? "This account"} is now the default Drive`,
                            )
                          }
                        >
                          Make default
                        </Button>
                      ) : null}
                      <Button
                        size="sm"
                        variant="ghost"
                        className="text-danger"
                        onClick={() =>
                          run(
                            call(
                              api.DELETE("/api/v1/media/drive/accounts/{connection_id}", {
                                params: { path: { connection_id: a.id } },
                              }),
                            ),
                            "Drive disconnected. Originals already saved there stay in it.",
                          )
                        }
                      >
                        Disconnect
                      </Button>
                    </div>
                  ) : null}
                </li>
              ))}
            </ul>
          </Panel>
        )}
        {accounts.length > 0 && d.waiting_photos ? (
          <p className="text-ink-soft text-sm">{d.waiting_photos} originals are queued for Drive.</p>
        ) : null}
        {accounts.length > 1 ? (
          <Panel>
            <SettingSwitch
              label="When a Drive is full, use my next Drive with room"
              help="The rest of that booking's originals go to your next connected Google account with space, and you get a note saying where. Face search and selection keep working either way."
              checked={d.spillover}
              disabled={!manage}
              onChange={(v) =>
                run(
                  call(api.PUT("/api/v1/media/drive/settings", { body: { spillover: v } })),
                  v ? "Full Drives hand over to the next one" : "Full Drives wait for space",
                )
              }
            />
          </Panel>
        ) : null}
      </Section>

      <Section icon={FolderTree} id="how" title="How originals are stored">
        <Panel>
          <p className="text-ink-soft text-sm">
            Full-size photos and RAW files are saved in your own Google Drive, in a folder called Studio
            Photos with a folder for each booking and function. The app can only see files it created or that
            you pick.
          </p>
        </Panel>
      </Section>
    </>
  );
}

export default function DriveSettingsPage() {
  return (
    <>
      <PageHeader
        title="Google Drive"
        description="Where your originals live. Galleries use smaller web copies; full-size files go to your Drive."
      />
      <Suspense fallback={<RowsSkeleton rows={2} />}>
        <Drive />
      </Suspense>
    </>
  );
}
