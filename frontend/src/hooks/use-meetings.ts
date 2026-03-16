import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { meetingsApi } from "@/lib/api";
import type { MeetingCreate } from "@/lib/types";

export function useMeetings(params?: {
  project_key?: string;
  limit?: number;
  offset?: number;
}) {
  return useQuery({
    queryKey: ["meetings", params],
    queryFn: () => meetingsApi.list(params),
  });
}

export function useMeeting(id: string) {
  return useQuery({
    queryKey: ["meeting", id],
    queryFn: () => meetingsApi.get(id),
    enabled: !!id,
  });
}

export function useProcessMeeting() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: MeetingCreate) => meetingsApi.process(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["meetings"] });
    },
  });
}
