import type { ReactNode } from "react";
import type { IllustrationName } from "./illustration";
import { DeviceArt } from "./iso/device-art";
import type { Device } from "./iso/devices";
import { wordsOf } from "./section-title";
import { topicDevice } from "./topics";

/** The device for each drawing a page may ask for by name. */
const drawn: Partial<Record<IllustrationName, Device>> = {
  calendar: "meeting", search: "search", people: "people", document: "review", chart: "metrics", plane: "mail", shield: "shield", spark: "agent",
};

export function EmptyState({
  title,
  heading: Heading = "h3",
  description,
  action,
  art,
  device,
}: {
  title: ReactNode;
  /** "h1" when the message is the whole page. */
  heading?: "h1" | "h3";
  description?: ReactNode;
  action?: ReactNode;
  art?: IllustrationName;
  /** The isometric device to draw. */
  device?: Device;
}) {
  return (
    <div className="flex flex-col items-center gap-4 rounded-card border border-dashed border-line px-6 py-12 text-center">
      <DeviceArt device={device ?? topicDevice(wordsOf(title)) ?? (art && drawn[art]) ?? "agent"} />
      <div className="max-w-sm">
        <Heading className="text-lg font-bold">{title}</Heading>
        {description ? <p className="mt-1.5 text-sm text-muted">{description}</p> : null}
      </div>
      {action}
    </div>
  );
}
