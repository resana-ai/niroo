"use client";

import { ManualLinks } from "./manual-links";
import { ArrowUpRight, BookOpen, ChevronDown, Compass, Search } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { guideTerms, useGuideSearch } from "./guide-search-keys";
import { deviceScene } from "@resana/ui/iso/devices";
import { IsoPicture } from "@resana/ui/iso/picture";
import { guideDevices, Station } from "./hiring-art";
import styles from "./product-guide.module.css";

const staffingDevices = ["cardfile", "archive", "people", "calculator"] as const;

type Props = {
  title: string;
  intro: string;
  sections: ReadonlyArray<readonly [string, string, string]>;
  prefix: string;
  fa: boolean;
};

export function ProductGuide({ title, intro, sections, prefix, fa }: Props) {
  const [query, setQuery] = useState("");
  const [current, setCurrent] = useState(0);
  const normalized = guideTerms(query);
  const entries = sections.map(([label, detail, path], index) => ({ label, detail, path, index }));
  // Show the selected guide and its neighbours on four physical stations.
  const staffing = current >= 4;
  const picture = useMemo(() => {
    const devices = staffing ? staffingDevices : guideDevices;
    const offset = staffing ? 2 : 0;
    return deviceScene(devices.map((device, index) => ({ id: String(index + offset), device })));
  }, [staffing]);
  const pins = staffing ? entries.slice(2, 6) : entries.slice(0, 4);
  const results = entries.filter(({ label, detail }) =>
    guideTerms(label + " " + detail).includes(normalized),
  );
  const groups = [
    fa ? "شروع کار" : "Getting started",
    fa ? "پیگیری و تصمیم" : "Review and decisions",
    fa ? "برنامه‌ریزی و بودجه" : "Staffing and budgets",
  ];
  const placeholder = fa ? "جست‌وجو در راهنما" : "Search the guide";
  const { field, onKeyDown } = useGuideSearch(
    query,
    () => setQuery(""),
    () => {
      const match = results[0];
      if (!match) return null;
      const id = "step-" + match.index;
      window.location.hash = id;
      return document.getElementById(id);
    },
  );

  useEffect(() => {
    function readHash() {
      const match = window.location.hash.match(/^#step-([0-5])$/);
      if (match) setCurrent(Number(match[1]));
    }
    readHash();
    window.addEventListener("hashchange", readHash);
    return () => window.removeEventListener("hashchange", readHash);
  }, []);
  return (
    <div className={styles.docs}>
      <aside>
        <label className={styles.search}>
          <Search size={17} aria-hidden />
          <input
            ref={field}
            value={query}
            type="search"
            aria-label={placeholder}
            placeholder={placeholder}
            onChange={(event) => setQuery(event.target.value)}
            aria-keyshortcuts="/"
            onKeyDown={onKeyDown}
          />
          <kbd aria-hidden>/</kbd>
        </label>
        {results.length === 0 && (
          <p role="status">{fa ? "موردی پیدا نشد." : "No matching guide sections."}</p>
        )}
        {groups.map((group, i) => {
          const items = results.filter(({ index }) => Math.floor(index / 2) === i);
          if (!items.length) return null;
          return (
            <details open key={group + normalized}>
              <summary>
                {group}
                <ChevronDown size={14} aria-hidden />
              </summary>
              {items.map(({ label, index }) => (
                <a
                  href={"#step-" + index}
                  aria-current={current === index ? "location" : undefined}
                  key={label}
                >
                  <BookOpen size={16} aria-hidden />
                  {label}
                </a>
              ))}
            </details>
          );
        })}
        <a className="col-span-full" href="#resource-map">
          <Compass size={16} aria-hidden />
          {fa ? "راهنمای امکانات، گردش‌های کار و API" : "Handbook, workflows and API"}
        </a>
      </aside>
      <div className={styles.guide}>
        <header>
          <div>
            <h1>{title}</h1>
            <p>{intro}</p>
            <a href={prefix + sections[0]?.[2]}>
              {fa ? "شروع کار" : "Get started"} <ArrowUpRight size={17} aria-hidden />
            </a>
          </div>
          <IsoPicture
            scene={picture}
            active={String(current)}
            onPress={(id) => {
              if (pins.some((e) => String(e.index) === id))
                document.getElementById("guide-pin-" + id)?.click();
            }}
          >
            {pins.map(({ label, index }) => (
              <a
                key={index}
                id={"guide-pin-" + index}
                className="iso-pin"
                data-pin={index}
                title={label}
                aria-label={label}
                href={"#step-" + index}
                aria-current={current === index ? "location" : undefined}
              >
                {(index + 1).toLocaleString(fa ? "fa-IR" : "en")}
              </a>
            ))}
          </IsoPicture>
        </header>
        <ManualLinks fa={fa} />
        <h2>{fa ? "مراحل کار" : "Explore the workflow"}</h2>
        <nav aria-label={title}>
          {entries.map(({ label, index }) => (
            <a
              key={label}
              href={"#step-" + index}
              aria-current={current === index ? "location" : undefined}
            >
              <Station guide index={index % 4} />
              {label}
            </a>
          ))}
        </nav>
        {entries.map(({ label, detail, path, index }) => (
          <section key={path} id={"step-" + index} tabIndex={-1}>
            <h2>{label}</h2>
            <p>{detail}</p>
            <a href={prefix + path}>
              {fa ? "باز کردن در برنامه" : "Open in app"} <ArrowUpRight size={17} aria-hidden />
            </a>
          </section>
        ))}
      </div>
    </div>
  );
}
