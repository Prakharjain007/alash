"use client";

import { ArrowDown, ArrowUp, FolderTree, HardDrive } from "lucide-react";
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
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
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
      showError(e, "That didn't work. Try again.");
    }
  }

  const manage = can("media.manage");
  const accounts = d.accounts ?? [];

  // The list is the order Drives are used in: the first is active, the next takes over when it's full.
  function move(index: number, by: -1 | 1) {
    const ids = accounts.map((a) => a.id);
    [ids[index], ids[index + by]] = [ids[index + by], ids[index]];
    const top = accounts.find((a) => a.id === ids[0]);
    void run(
      call(api.PUT("/api/v1/media/drive/order", { body: { ids } })),
      index + by === 0
        ? `${top?.google_email ?? "This account"} is now the active Drive`
        : "Drive order saved",
    );
  }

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
          <AlertDescription>
            {params.get("error") === "scope"
              ? "Google Drive wasn't connected because the Drive box was left unticked on Google's screen. Connect again and tick it."
              : "Google Drive wasn't connected. Try again and allow access."}
          </AlertDescription>
        </Alert>
      ) : null}

      <Section
        look="band"
        tone="peacock"
        icon={HardDrive}
        id="connection"
        title="Connected accounts"
        description="New originals, from bookings and shares, go to the active Drive. Connect more Google accounts for when it fills up: they take over in the order listed here. A booking or function folder can still pick its own Drive."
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
            <ol
              className="divide-line divide-y"
              aria-label="Google Drive accounts, in the order they are used"
            >
              {accounts.map((a, i) => (
                <li
                  key={a.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 sm:px-6"
                >
                  <div className="flex min-w-0 items-start gap-3">
                    {accounts.length > 1 ? (
                      <span className="text-ink-muted w-4 pt-px text-sm tabular-nums" aria-hidden>
                        {i + 1}
                      </span>
                    ) : null}
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-ink text-sm font-medium">{a.google_email ?? "Google account"}</p>
                        {a.is_default ? <Badge variant="info">Active</Badge> : null}
                        <Badge variant={a.status === "active" ? "success" : "danger"}>
                          {a.status === "active" ? "Connected" : "Needs attention"}
                        </Badge>
                        {a.full ? <Badge variant="warning">Full</Badge> : null}
                      </div>
                      <StorageBar account={a} />
                      {!a.is_default && accounts.length > 1 ? (
                        <p className="text-ink-muted text-caption">
                          {a.full
                            ? "Full: skipped until it has space again"
                            : i === 1
                              ? "Takes over when the active Drive is full"
                              : `Next after Drive ${i}`}
                        </p>
                      ) : null}
                      {a.status !== "active" && a.last_error ? (
                        <p role="alert" className="text-danger text-sm">
                          {a.last_error}
                        </p>
                      ) : null}
                    </div>
                  </div>
                  {manage ? (
                    <div className="flex flex-wrap items-center gap-2">
                      {accounts.length > 1 ? (
                        <>
                          <Button
                            size="icon-sm"
                            variant="ghost"
                            aria-label={`Move ${a.google_email ?? "this Drive"} up`}
                            disabled={i === 0}
                            onClick={() => move(i, -1)}
                          >
                            <ArrowUp aria-hidden />
                          </Button>
                          <Button
                            size="icon-sm"
                            variant="ghost"
                            aria-label={`Move ${a.google_email ?? "this Drive"} down`}
                            disabled={i === accounts.length - 1}
                            onClick={() => move(i, 1)}
                          >
                            <ArrowDown aria-hidden />
                          </Button>
                        </>
                      ) : null}
                      {!a.is_default ? (
                        <Button
                          size="sm"
                          variant="outline"
                          aria-label={`Make ${a.google_email ?? "this Drive"} active`}
                          onClick={() =>
                            run(
                              call(
                                api.PATCH("/api/v1/media/drive/accounts/{connection_id}", {
                                  params: { path: { connection_id: a.id } },
                                  body: { is_default: true },
                                }),
                              ),
                              `${a.google_email ?? "This account"} is now the active Drive`,
                            )
                          }
                        >
                          Make active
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
            </ol>
          </Panel>
        )}
        {accounts.length > 0 && d.waiting_photos ? (
          <p className="text-ink-soft text-sm">{d.waiting_photos} originals are queued for Drive.</p>
        ) : null}
        {accounts.length > 1 ? (
          <Panel>
            <SettingSwitch
              label="When a Drive is full, use my next Drive with room"
              help="The rest of that booking's or share's originals go to the next Drive in the list above that has space, and you get a note saying where. Spotlight, selection and share links keep working either way."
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

      <Section look="ruled" tone="peacock" icon={FolderTree} id="how" title="How originals are stored">
        <Panel>
          <p className="text-ink-soft text-sm">
            Full-size photos and RAW files are saved in your own Google Drive, in a folder called Studio
            Photos with a folder for each booking and function, and a Shares folder for share links. The app
            can only see files it created or that you pick.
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
