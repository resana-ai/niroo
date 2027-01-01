import type { ReactNode } from "react";
import { Messages } from "@/components/messages";
import "@/styles/views.css";

export default function Layout({ children }: { children: ReactNode }) {
  return <Messages only={["start"]}>{children}</Messages>;
}
