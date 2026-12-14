"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import logo from "@/app/icon.png";
import { cx } from "@/lib/cx";
import { CommandBar } from "./command-bar";
import { ContextBar } from "./context-bar";
import { useHealth } from "./health";
import { CloseIcon, MenuIcon, MoonIcon, SunIcon } from "./icons";
import { NAV } from "./nav";
import { useScan } from "./scan/scan-provider";
import { toggleTheme, useTheme } from "./theme";
import { Modal } from "./ui/modal";

function Brand() {
  return (
    <Link href="/" className="flex items-center gap-2.5 rounded-md">
      <Image src={logo} alt="" width={32} height={32} className="rounded-md border border-line" />
      <span className="text-[15px] font-semibold tracking-tight">FatouraAI</span>
    </Link>
  );
}

function ScanBadge() {
  const { phase } = useScan();
  if (phase === "uploading" || phase === "working")
    return (
      <span className="ml-auto size-1.5 rounded-full bg-ring">
        <span className="sr-only">Scan running</span>
      </span>
    );
  if (phase === "review" || phase === "saving")
    return (
      <span className="ml-auto rounded-full border border-current px-2 text-[11px] opacity-80">Review</span>
    );
  return null;
}

function Navigation({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Main" className="flex flex-col gap-1">
      {NAV.map(({ href, label, icon: Icon }) => {
        const active = pathname === href;
        return (
          <Link
            key={href}
            href={href}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={cx(
              "flex h-8 items-center gap-3 rounded-md px-2.5 text-sm",
              active ? "bg-raised font-semibold text-fg" : "text-muted hover:bg-raised hover:text-fg",
            )}
          >
            <Icon className="size-4" />
            <span>{label}</span>
            {href === "/scan" && (
              <span className="ml-auto flex">
                <ScanBadge />
              </span>
            )}
          </Link>
        );
      })}
    </nav>
  );
}

function SidebarFooter() {
  const { status, database } = useHealth();
  const theme = useTheme();
  const label = { checking: "Connecting", online: "API online", offline: "API offline" }[status];
  return (
    <div className="mt-auto space-y-2 border-t border-line pt-4">
      <p role="status" className="flex items-center gap-2 px-3 text-xs text-muted">
        <span
          className={cx(
            "size-2 rounded-full",
            status === "online" && "bg-ok",
            status === "offline" && "bg-danger",
            status === "checking" && "animate-pulse bg-muted",
          )}
        />
        {label}
        {status === "online" && database && <span className="ml-auto font-mono">{database}</span>}
      </p>
      <button
        type="button"
        onClick={toggleTheme}
        className="flex h-9 w-full items-center gap-3 rounded-md px-3 text-sm text-muted hover:bg-raised hover:text-fg"
      >
        {theme === "dark" ? <SunIcon /> : <MoonIcon />}
        {theme === "dark" ? "Light theme" : "Dark theme"}
      </button>
    </div>
  );
}

export function Shell({ children }: { children: React.ReactNode }) {
  const [drawer, setDrawer] = useState(false);
  const close = () => setDrawer(false);

  return (
    <div className="min-h-dvh lg:pl-60">
      <a
        href="#main"
        className="sr-only z-50 rounded-md bg-fg px-4 py-2 text-sm text-bg focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        Skip to content
      </a>
      <aside className="fixed inset-y-0 left-0 hidden w-60 flex-col gap-6 border-r border-line bg-bg p-4 lg:flex">
        <Brand />
        <Navigation />
        <SidebarFooter />
      </aside>

      <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-line bg-bg px-3 sm:px-8">
        <button
          type="button"
          onClick={() => setDrawer(true)}
          aria-label="Open menu"
          className="grid size-9 place-items-center rounded-md border border-line lg:hidden"
        >
          <MenuIcon />
        </button>
        <ContextBar />
        <CommandBar />
      </header>

      <Modal open={drawer} onClose={close} label="Menu" className="drawer">
        <div className="flex h-full flex-col gap-6 p-4">
          <div className="flex items-center justify-between">
            <span onClick={close}>
              <Brand />
            </span>
            <button type="button" onClick={close} aria-label="Close menu" className="grid size-9 place-items-center rounded-md">
              <CloseIcon />
            </button>
          </div>
          <Navigation onNavigate={close} />
          <SidebarFooter />
        </div>
      </Modal>

      <main id="main" className="mx-auto w-full max-w-6xl px-4 py-8 sm:px-8 sm:py-10">
        {children}
      </main>
    </div>
  );
}
