import type { ReactNode } from "react";
import { Messages } from "@/components/messages";

export default function Layout({ children }: { children: ReactNode }) {
  return <Messages only={["me", "chat"]}>{children}</Messages>;
}
