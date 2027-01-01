import { deviceScene } from "@resana/ui/iso/devices";

// Keep the server's path order and the browser's pin IDs identical.
const devices = ["broadcast", "agent", "booking"] as const;
export const scene = deviceScene(devices.map((device, index) => ({ id: String(index), device })));
