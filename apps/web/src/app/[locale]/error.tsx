"use client";

import { PageTitle } from "@resana/ui/page-art";
import { Button } from "@resana/ui/button";
import { NirooMark } from "@resana/ui/product-icon";
import Link from "next/link";
import { useEffect } from "react";
import { useChrome } from "@/components/chrome";

export default function ErrorPage({
  error,
  retry,
}: {
  error: Error & { digest?: string };
  retry: () => void;
}) {
  const chrome = useChrome();
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <main className="grid min-h-[70dvh] place-items-center px-4">
      <div className="flex max-w-sm flex-col items-center gap-4 text-center">
        <NirooMark size={56} />
        <PageTitle className="text-2xl font-bold" device="tools" center>
          {chrome.errorTitle}
        </PageTitle>
        <p className="text-muted">{chrome.errorBody}</p>
        {error.digest ? <p className="latin text-xs text-muted">{error.digest}</p> : null}
        <div className="flex gap-2">
          <Button variant="primary" onClick={retry}>
            {chrome.retry}
          </Button>
          <Link
            href="/"
            className="inline-flex h-11 items-center rounded-control px-4 font-semibold hover:bg-fg/5"
          >
            {chrome.home}
          </Link>
        </div>
      </div>
    </main>
  );
}
