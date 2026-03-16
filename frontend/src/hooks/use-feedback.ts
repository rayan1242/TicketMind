import { useMutation } from "@tanstack/react-query";
import { feedbackApi } from "@/lib/api";
import type { FeedbackCreate } from "@/lib/types";

export function useFeedback() {
  return useMutation({
    mutationFn: (data: FeedbackCreate) => feedbackApi.submit(data),
  });
}
