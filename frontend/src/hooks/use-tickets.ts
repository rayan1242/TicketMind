import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ticketsApi } from "@/lib/api";
import type { TicketUpdate } from "@/lib/types";

export function useUpdateTicket(meetingId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: TicketUpdate }) =>
      ticketsApi.update(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["meeting", meetingId] });
    },
  });
}
