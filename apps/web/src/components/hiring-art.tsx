"use client";

import { type Device, deviceScene } from "@resana/ui/iso/devices";
import { mountScene, renderScene, VIEW } from "@resana/ui/iso/engine";
import { useEffect, useMemo, useRef } from "react";
import { useNearby } from "./nearby";

export const copy = {
  fa: [
    "بگویید دنبال چه همکاری هستید",
    "شغل را با زبان خودتان توضیح دهید. نیرو آگهی را پیش‌نویس می‌کند، از متقاضیان سؤال می‌پرسد و برای هماهنگی مصاحبه کمک می‌کند.",
    "آگهی با تأیید شما منتشر می‌شود",
    ["تعریف شغل", "دربارهٔ کار، حقوق و ساعت‌ها توضیح دهید و متن آگهی را پیش از انتشار بخوانید."],
    ["بررسی متقاضیان", "پاسخ هر نفر و دلیل پیشنهاد نیرو را کنار هم ببینید."],
    ["هماهنگی مصاحبه", "افراد موردنظرتان را انتخاب کنید و زمان‌های پیشنهادی را بررسی کنید."],
  ],
  en: [
    "Tell Niroo who you need to hire",
    "Describe the role in your own words. Niroo drafts the ad, asks candidates about the work and helps you plan interviews.",
    "Review the ad before publication",
    [
      "Describe the role",
      "Answer a few questions about the work, pay and hours. Review the ad before it goes out.",
    ],
    ["Review candidates", "See how each person answered, with reasons for every recommendation."],
    ["Book interviews", "Choose whom to invite and review the proposed schedule."],
  ],
} as const;

// These IDs match the keyboard controls and pins in both public and private hiring views.
export const compose = (...devices: [Device, Device, Device]) =>
  deviceScene(devices.map((device, index) => ({ id: String(index), device })));
export const isStep = (id: string | null): id is string => id !== null && /^[0-2]$/.test(id);
const stations = ["board", "agent", "calendar", "people"] as const;
export const guideDevices = ["journal", "approval", "cardfile", "archive"] as const;
const single = (device: Device) => {
  const scene = deviceScene([device]);
  return { scene, markup: { __html: renderScene(scene) } };
};

export function Station({ index, guide = false }: { index: number; guide?: boolean }) {
  const svg = useRef<SVGSVGElement>(null);
  const nearby = useNearby(svg);
  const devices = guide ? guideDevices : stations;
  const device = devices[index] ?? devices[0];
  const drawing = useMemo(() => (nearby ? single(device) : null), [device, nearby]);
  useEffect(() => {
    if (!svg.current || !drawing) return;
    const mounted = mountScene(svg.current, drawing.scene);
    return () => mounted.destroy();
  }, [drawing]);
  return (
    <svg
      ref={svg}
      aria-hidden
      className="iso-scene"
      viewBox={`0 0 ${VIEW[0]} ${VIEW[1]}`}
      dangerouslySetInnerHTML={drawing?.markup}
    />
  );
}
