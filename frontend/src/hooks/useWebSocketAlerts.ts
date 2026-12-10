import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { WebSocketNotificationPayload } from "../types";

export interface LiveToast {
  id: string;
  application_id: string | null;
  title: string;
  body: string;
}

export function useWebSocketAlerts(enabled: boolean) {
  const queryClient = useQueryClient();
  const [toast, setToast] = useState<LiveToast | null>(null);

  useEffect(() => {
    if (!enabled) return;

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/ws/notifications/`;
    const socket = new WebSocket(wsUrl);

    socket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as WebSocketNotificationPayload;
        if (data.type === "notification_new") {
          queryClient.invalidateQueries({ queryKey: ["applications"] });
          queryClient.invalidateQueries({ queryKey: ["stats"] });
          queryClient.invalidateQueries({ queryKey: ["notifications"] });
          setToast({
            id: data.payload.notification_id,
            application_id: data.payload.application_id,
            title: data.payload.title,
            body: data.payload.body,
          });
        }
      } catch {
        // Ignore malformed frames
      }
    };

    return () => {
      socket.close();
    };
  }, [enabled, queryClient]);

  return {
    toast,
    dismissToast: () => setToast(null),
  };
}
