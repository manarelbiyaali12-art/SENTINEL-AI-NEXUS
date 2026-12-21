import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import type { LiveTransaction } from "../types";

type Status = "idle" | "running" | "paused" | "stopped" | "finished" | "error";

interface StreamState {
  status: Status; speed: number; items: LiveTransaction[]; toast: LiveTransaction | null;
  start: () => void; pause: () => void; stop: () => void; reset: () => Promise<void>;
  setSpeed: (speed: number) => void; dismissToast: () => void;
}

const StreamContext = createContext<StreamState | null>(null);

/** Flux temps réel partagé par toutes les pages (Server-Sent Events). */
export function StreamProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>("idle");
  const [speed, setSpeedValue] = useState(2);
  const [items, setItems] = useState<LiveTransaction[]>([]);
  const [toast, setToast] = useState<LiveTransaction | null>(null);
  const source = useRef<EventSource | null>(null);
  const cursor = useRef(0); // position de reprise dans l'ensemble de démonstration
  const queryClient = useQueryClient();

  const close = useCallback(() => {
    source.current?.close();
    source.current = null;
  }, []);

  const open = useCallback((atSpeed: number) => {
    close();
    const events = new EventSource(`/api/v1/stream?start=${cursor.current}&speed=${atSpeed}`);
    events.onmessage = (event) => {
      const tx = JSON.parse(event.data) as LiveTransaction;
      cursor.current = tx.index + 1;
      setItems((previous) => [...previous, tx]);
      if (tx.is_fraud) {
        setToast(tx);
        void queryClient.invalidateQueries({ queryKey: ["alerts"] });
      }
    };
    events.addEventListener("end", () => { close(); setStatus("finished"); });
    events.onerror = () => { close(); setStatus("error"); };
    source.current = events;
    setStatus("running");
  }, [close, queryClient]);

  useEffect(() => close, [close]);

  const value: StreamState = {
    status, speed, items, toast,
    start: () => {
      // « Démarrer » après « Stop » ou la fin repart du début : on vide la liste.
      if (status === "stopped" || status === "finished") { cursor.current = 0; setItems([]); }
      open(speed);
    },
    pause: () => { close(); setStatus("paused"); },
    stop: () => { close(); cursor.current = 0; setStatus("stopped"); },
    reset: async () => {
      close(); cursor.current = 0; setItems([]); setToast(null); setStatus("idle");
      // Reinitialiser le flux local sans effacer les dossiers bancaires.
      await queryClient.invalidateQueries({ queryKey: ["alerts"] });
    },
    setSpeed: (next) => { setSpeedValue(next); if (source.current) open(next); },
    dismissToast: () => setToast(null),
  };

  return <StreamContext.Provider value={value}>{children}</StreamContext.Provider>;
}

export function useStream(): StreamState {
  const context = useContext(StreamContext);
  if (!context) throw new Error("useStream doit être utilisé dans StreamProvider");
  return context;
}
