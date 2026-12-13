"use client";

import { MailPlus, Users } from "lucide-react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { PageContainer, PageHeader, Panel, Section } from "@/components/layout/page";
import { Field } from "@/components/shared/form-layout";
import { RowActions } from "@/components/shared/row-actions";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useCan, useMe } from "@/features/auth/me-context";
import { displayPhone } from "@/features/clients/people";
import { AccessDialog } from "@/features/team/access-dialog";
import { keys, useInvitations, useMembers, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatDate } from "@/lib/format";

const ROLES = [
  { value: "manager", label: "Manager", help: "Everything, including bookings, money and the team." },
  { value: "photographer", label: "Photographer", help: "Sees only the functions they're assigned to." },
  { value: "editor", label: "Editor", help: "Sees only the functions they're assigned to." },
  {
    value: "sales",
    label: "Sales and front desk",
    help: "Enquiries, clients, bookings and quotations. No settings or team.",
  },
  {
    value: "accountant",
    label: "Accountant",
    help: "Invoices, payments, expenses and reports. Sees bookings and clients, can't change them.",
  },
  { value: "viewer", label: "View only", help: "Sees bookings, clients and money. Can't change anything." },
] as const;
type AssignableRole = (typeof ROLES)[number]["value"];

const ROLE_LABEL: Record<string, string> = {
  owner: "Owner",
  manager: "Manager",
  photographer: "Photographer",
  editor: "Editor",
  sales: "Sales and front desk",
  accountant: "Accountant",
  viewer: "View only",
};

function RoleBadge({ role }: { role: string }) {
  return <Badge variant={role === "owner" ? "info" : "neutral"}>{ROLE_LABEL[role] ?? role}</Badge>;
}

const inviteSchema = z.object({
  email: z.email("Enter a valid email address"),
  role: z.enum(["manager", "photographer", "editor", "sales", "accountant", "viewer"]),
});

function InviteDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof inviteSchema>>({
    resolver: zodResolver(inviteSchema),
    defaultValues: { email: "", role: "photographer" },
  });
  const role = useWatch({ control: form.control, name: "role" });
  const emailError = form.formState.errors.email?.message;
  const onSubmit = form.handleSubmit(async (body) => {
    setError(null);
    try {
      await call(api.POST("/api/v1/team/invitations", { body }));
      await qc.invalidateQueries({ queryKey: keys.invitations });
      toast.success(`Invitation sent to ${body.email}`);
      form.reset({ email: "", role: body.role });
      onOpenChange(false);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't send the invitation.");
    }
  });
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Invite a team member</DialogTitle>
          <DialogDescription>They get an email link that works for 7 days.</DialogDescription>
        </DialogHeader>
        <form id="invite-form" noValidate className="space-y-4" onSubmit={onSubmit}>
          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
          <Field label="Email" htmlFor="invite-email" error={emailError}>
            <Input
              id="invite-email"
              type="email"
              aria-invalid={emailError ? true : undefined}
              aria-describedby={emailError ? "invite-email-error" : undefined}
              {...form.register("email")}
            />
          </Field>
          <Field label="Role" required htmlFor="invite-role" hint={ROLES.find((r) => r.value === role)?.help}>
            <NativeSelect id="invite-role" aria-describedby="invite-role-hint" {...form.register("role")}>
              {ROLES.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </NativeSelect>
          </Field>
        </form>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="invite-form"
            state={form.formState.isSubmitting ? "pending" : "idle"}
            disabled={form.formState.isSubmitting}
          >
            {form.formState.isSubmitting ? "Sending…" : "Send invitation"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function TeamPage() {
  const me = useMe();
  const can = useCan();
  const qc = useQueryClient();
  const manage = can("team.manage");
  const members = useMembers();
  const invitations = useInvitations(manage);
  const [inviting, setInviting] = useState(false);
  const [access, setAccess] = useState<S["MemberOut"] | null>(null);

  async function changeRole(member: S["MemberOut"], role: AssignableRole) {
    try {
      await call(
        api.PATCH("/api/v1/team/members/{membership_id}", {
          params: { path: { membership_id: member.id } },
          body: { role },
        }),
      );
      await qc.invalidateQueries({ queryKey: keys.members });
      toast.success(`${member.full_name ?? member.email} is now ${role}`);
    } catch (e) {
      showError(e, "Couldn't change the role.");
    }
  }

  async function removeMember(member: S["MemberOut"]) {
    try {
      await call(
        api.DELETE("/api/v1/team/members/{membership_id}", {
          params: { path: { membership_id: member.id } },
        }),
      );
      await qc.invalidateQueries({ queryKey: keys.members });
      toast.success(`${member.full_name ?? member.email} removed from the team`);
    } catch (e) {
      showError(e, "Couldn't remove the member.");
    }
  }

  async function revoke(invitation: S["InvitationOut"]) {
    try {
      await call(
        api.DELETE("/api/v1/team/invitations/{invitation_id}", {
          params: { path: { invitation_id: invitation.id } },
        }),
      );
      await qc.invalidateQueries({ queryKey: keys.invitations });
      toast.success("Invitation withdrawn");
    } catch (e) {
      showError(e, "Couldn't withdraw the invitation.");
    }
  }

  return (
    <PageContainer>
      <PageHeader
        title="Team"
        description="People who sign in to this studio. Freelance crew live on the Crew page."
        actions={manage ? <Button onClick={() => setInviting(true)}>Invite member</Button> : null}
      />
      <Section look="band" tone="info" icon={Users} id="members" title="Members">
        {members.isPending ? <RowsSkeleton rows={3} /> : null}
        {members.isError ? <ErrorState error={members.error} onRetry={() => members.refetch()} /> : null}
        {members.data ? (
          <Panel flush>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead className="hidden sm:table-cell">Email or mobile</TableHead>
                  <TableHead>Role</TableHead>
                  {manage ? (
                    <TableHead className="w-0">
                      <span className="sr-only">Actions</span>
                    </TableHead>
                  ) : null}
                </TableRow>
              </TableHeader>
              <TableBody>
                {members.data.map((m) => {
                  const editable = manage && m.role !== "owner" && m.user_id !== me.user.id;
                  const who = m.full_name ?? m.email ?? m.phone ?? "member";
                  return (
                    <TableRow key={m.id}>
                      <TableCell className="text-ink font-medium">
                        {m.full_name ?? <span className="text-ink-muted font-normal">—</span>}
                        {m.user_id === me.user.id ? (
                          <span className="text-ink-muted ml-2 text-sm font-normal">(you)</span>
                        ) : null}
                      </TableCell>
                      <TableCell className="text-ink-soft hidden sm:table-cell">
                        {m.email ??
                          (m.phone ? (
                            <span className="tabular-nums">{displayPhone(m.phone)}</span>
                          ) : (
                            <span className="text-ink-muted">—</span>
                          ))}
                      </TableCell>
                      <TableCell>
                        {editable ? (
                          <NativeSelect
                            aria-label={`Role for ${m.full_name ?? m.email}`}
                            className="w-48"
                            value={m.role}
                            onChange={(e) => changeRole(m, e.target.value as AssignableRole)}
                          >
                            {ROLES.map((r) => (
                              <option key={r.value} value={r.value}>
                                {r.label}
                              </option>
                            ))}
                          </NativeSelect>
                        ) : (
                          <RoleBadge role={m.role} />
                        )}
                        {m.custom_access ? (
                          <Badge variant="info" className="mt-1">
                            Custom access
                          </Badge>
                        ) : null}
                      </TableCell>
                      {manage ? (
                        <TableCell className="text-right">
                          {editable ? (
                            <RowActions
                              label={`Actions for ${who}`}
                              actions={[
                                { label: "Change access", onSelect: () => setAccess(m) },
                                {
                                  label: "Remove from team",
                                  destructive: true,
                                  onSelect: () => removeMember(m),
                                },
                              ]}
                            />
                          ) : null}
                        </TableCell>
                      ) : null}
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </Panel>
        ) : null}
      </Section>

      {manage && invitations.data && invitations.data.length > 0 ? (
        <Section
          look="ruled"
          tone="info"
          icon={MailPlus}
          id="pending"
          title="Waiting to join"
          description="Invitations that haven't been accepted yet."
        >
          <Panel flush>
            <ul className="divide-line divide-y">
              {invitations.data.map((inv) => (
                <li key={inv.id} className="flex items-center justify-between gap-4 px-4 py-3">
                  <div className="min-w-0 space-y-1">
                    <p className="text-ink truncate font-medium">{inv.email}</p>
                    <p className="text-ink-soft flex flex-wrap items-center gap-2 text-sm">
                      <RoleBadge role={inv.role} />
                      <span>
                        Link valid until{" "}
                        <span className="text-base tabular-nums">{formatDate(inv.expires_at)}</span>
                      </span>
                    </p>
                  </div>
                  <RowActions
                    label={`Actions for ${inv.email}`}
                    actions={[
                      { label: "Withdraw invitation", destructive: true, onSelect: () => revoke(inv) },
                    ]}
                  />
                </li>
              ))}
            </ul>
          </Panel>
        </Section>
      ) : null}
      <InviteDialog open={inviting} onOpenChange={setInviting} />
      <AccessDialog member={access} onOpenChange={(open) => !open && setAccess(null)} />
    </PageContainer>
  );
}
