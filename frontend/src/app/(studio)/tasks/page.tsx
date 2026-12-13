"use client";

import { useState } from "react";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useCan } from "@/features/auth/me-context";
import { TaskDialog, TaskList } from "@/features/crm/tasks";

export default function TasksPage() {
  const can = useCan();
  const [view, setView] = useState<"open" | "all">("open");
  const [adding, setAdding] = useState(false);
  return (
    <PageContainer>
      <PageHeader
        assistant={{ area: "tasks" }}
        title="Tasks"
        description="Follow-ups for clients and bookings. Due reminders arrive in the bell."
        actions={can("clients.write") ? <Button onClick={() => setAdding(true)}>Add task</Button> : null}
      />
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <Tabs value={view} onValueChange={(v) => setView(v as "open" | "all")}>
            <TabsList>
              <TabsTrigger value="open">To do</TabsTrigger>
              <TabsTrigger value="all">All, including done</TabsTrigger>
            </TabsList>
          </Tabs>
        </div>
        <TaskList filter={{ include_done: view === "all" }} showAdd={false} />
      </div>
      <TaskDialog open={adding} onOpenChange={setAdding} />
    </PageContainer>
  );
}
