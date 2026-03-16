"use client";

import { useEffect, useMemo, useState } from "react";
import type { Ticket, TicketUpdate } from "@/lib/types";
import { TicketCard } from "./ticket-card";
import { useJiraPush } from "@/hooks/use-jira";
import { useUpdateTicket } from "@/hooks/use-tickets";
import { toast } from "sonner";
import { TicketEditModal } from "./ticket-edit-modal";

interface TicketListProps {
  tickets: Ticket[];
  meetingId: string;
  projectKey: string;
}

export function TicketList({ tickets, meetingId, projectKey }: TicketListProps) {
  const [localTickets, setLocalTickets] = useState<Ticket[]>(tickets);
  const [editingTicket, setEditingTicket] = useState<Ticket | null>(null);
  const [editedTicketIds, setEditedTicketIds] = useState<Set<string>>(new Set());
  const [selectedIds, setSelectedIds] = useState<Set<string>>(
    new Set(tickets.filter((t) => t.status === "pending" && !t.is_duplicate).map((t) => t.id))
  );
  const jiraPush = useJiraPush();
  const updateTicket = useUpdateTicket(meetingId);

  useEffect(() => {
    setLocalTickets(tickets);
    setSelectedIds(new Set(tickets.filter((t) => t.status === "pending" && !t.is_duplicate).map((t) => t.id)));
  }, [tickets]);

  function toggleTicket(id: string) {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function selectAll() {
    setSelectedIds(
      new Set(localTickets.filter((t) => t.status === "pending").map((t) => t.id))
    );
  }

  function deselectAll() {
    setSelectedIds(new Set());
  }

  async function handlePush() {
    const ids = Array.from(selectedIds);
    if (ids.length === 0) {
      toast.warning("Select at least one ticket to push.");
      return;
    }

    try {
      const results = await jiraPush.mutateAsync({
        project_key: projectKey,
        ticket_ids: ids,
      });
      const succeeded = results.filter((r) => r.success).length;
      const failed = results.filter((r) => !r.success).length;

      if (succeeded > 0) toast.success(`Pushed ${succeeded} tickets to Jira!`);
      if (failed > 0) toast.error(`${failed} tickets failed to push.`);

      if (succeeded > 0) {
        setLocalTickets((prev) =>
          prev.map((t) =>
            ids.includes(t.id)
              ? {
                  ...t,
                  status: "pushed",
                }
              : t
          )
        );
      }
    } catch {
      toast.error("Failed to push tickets to Jira.");
    }
  }

  async function handleSaveEdit(id: string, data: TicketUpdate) {
    const updated = await updateTicket.mutateAsync({ id, data });
    setLocalTickets((prev) => prev.map((t) => (t.id === id ? updated : t)));
    setEditedTicketIds((prev) => new Set(prev).add(id));
    setEditingTicket(null);
    toast.success("Ticket updated.");
  }

  const pendingCount = useMemo(
    () => localTickets.filter((t) => t.status === "pending").length,
    [localTickets]
  );

  return (
    <div className="space-y-4">
      {/* Batch actions bar */}
      {pendingCount > 0 && (
        <div className="flex items-center justify-between rounded-lg border bg-gray-50 dark:bg-gray-900 p-3">
          <div className="flex items-center gap-3 text-sm">
            <span className="text-gray-600 dark:text-gray-400">
              {selectedIds.size} of {pendingCount} selected
            </span>
            <button
              onClick={selectAll}
              className="text-brand-600 hover:underline text-sm"
            >
              Select all
            </button>
            <button
              onClick={deselectAll}
              className="text-gray-500 hover:underline text-sm"
            >
              Clear
            </button>
          </div>
          <button
            onClick={handlePush}
            disabled={selectedIds.size === 0 || jiraPush.isPending}
            className="rounded-lg bg-brand-600 px-4 py-2 text-sm text-white font-medium hover:bg-brand-700 disabled:opacity-50 transition-colors flex items-center gap-2"
          >
            {jiraPush.isPending ? (
              <>
                <div className="animate-spin rounded-full h-3 w-3 border-b-2 border-white" />
                Pushing...
              </>
            ) : (
              `Push ${selectedIds.size} to Jira`
            )}
          </button>
        </div>
      )}

      {/* Ticket cards */}
      <div className="space-y-3">
        {localTickets.map((ticket) => (
          <TicketCard
            key={ticket.id}
            ticket={ticket}
            meetingId={meetingId}
            selected={selectedIds.has(ticket.id)}
            edited={editedTicketIds.has(ticket.id)}
            onToggle={toggleTicket}
            onEdit={setEditingTicket}
          />
        ))}
      </div>

      <TicketEditModal
        open={!!editingTicket}
        ticket={editingTicket}
        onClose={() => setEditingTicket(null)}
        onSave={handleSaveEdit}
        saving={updateTicket.isPending}
      />
    </div>
  );
}
