import React, { useState } from "react";
import { NavLink, Link } from "react-router-dom";
import {
  BarChart3,
  BookOpenCheck,
  FileStack,
  GitCompareArrows,
  LayoutDashboard,
  Menu,
  MessageSquareQuote,
  Search,
  ShieldCheck,
  X,
} from "lucide-react";
import type { Collection } from "../types";

interface LayoutProps {
  collections: Collection[];
  selectedCollectionId: string;
  onSelectCollection: (id: string) => void;
  children: React.ReactNode;
}

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/documents", label: "Documents", icon: FileStack },
  { to: "/summaries", label: "AI Summary Workspace", icon: BookOpenCheck },
  { to: "/ask", label: "Ask AI", icon: MessageSquareQuote },
  { to: "/contradictions", label: "Contradictions", icon: GitCompareArrows },
  { to: "/search", label: "Search Explorer", icon: Search },
  { to: "/evaluation", label: "Performance & Eval", icon: BarChart3 },
];

export const Layout: React.FC<LayoutProps> = ({
  collections,
  selectedCollectionId,
  onSelectCollection,
  children,
}) => {
  const [mobileOpen, setMobileOpen] = useState(false);

  const navContent = (
    <div className="flex h-full flex-col justify-between">
      <div>
        <div className="flex items-center gap-2.5 px-4 py-5">
          <Link to="/" className="flex items-center gap-2.5 text-slate-900">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white shadow-xs">
              <ShieldCheck className="h-5 w-5 text-blue-300" aria-hidden="true" />
            </div>
            <div>
              <span className="block text-sm font-bold tracking-tight text-slate-900">VeritasDoc AI</span>
              <span className="block text-[11px] font-medium text-slate-500">PS3 Intelligence</span>
            </div>
          </Link>
        </div>

        {/* Active Collection Selector */}
        <div className="px-3 pb-4">
          <label htmlFor="global-collection-select" className="block px-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Active Collection
          </label>
          <select
            id="global-collection-select"
            value={selectedCollectionId}
            onChange={(e) => onSelectCollection(e.target.value)}
            className="mt-1.5 w-full rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-xs font-medium text-slate-800 shadow-2xs"
          >
            {collections.length === 0 ? (
              <option value="">No collections yet</option>
            ) : (
              collections.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.total_pages}p)
                </option>
              ))
            )}
          </select>
        </div>

        <nav aria-label="Primary" className="space-y-1 px-3">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-2.5 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? "bg-slate-900 text-white shadow-xs"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="border-t border-slate-200 p-4 text-xs text-slate-500">
        <p className="font-medium text-slate-700">Page-Level Provenance</p>
        <p className="mt-0.5 leading-relaxed">
          Every claim &amp; answer is linked to source documents and exact page numbers.
        </p>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <a href="#main-content" className="skip-link visually-hidden fixed left-3 top-3 z-50 rounded-md bg-slate-900 px-3 py-2 text-xs font-semibold text-white">
        Skip to main content
      </a>

      {/* Mobile header */}
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
        <Link to="/" className="flex items-center gap-2 font-bold text-slate-900">
          <ShieldCheck className="h-5 w-5 text-blue-700" aria-hidden="true" />
          <span>VeritasDoc AI</span>
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen((o) => !o)}
          aria-label="Toggle navigation menu"
          aria-expanded={mobileOpen}
          className="rounded-lg border border-slate-200 p-2 text-slate-700"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </header>

      <div className="flex min-h-screen">
        {/* Desktop sidebar */}
        <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:block">
          <div className="sticky top-0 h-screen overflow-y-auto">{navContent}</div>
        </aside>

        {/* Mobile drawer */}
        {mobileOpen && (
          <div className="fixed inset-0 z-40 flex lg:hidden">
            <div className="w-72 border-r border-slate-200 bg-white shadow-xl">{navContent}</div>
            <button
              type="button"
              aria-label="Close navigation drawer"
              className="flex-1 bg-slate-900/40"
              onClick={() => setMobileOpen(false)}
            />
          </div>
        )}

        <main id="main-content" tabIndex={-1} className="min-w-0 flex-1 p-5 sm:p-8">
          <div className="mx-auto max-w-7xl">{children}</div>
        </main>
      </div>
    </div>
  );
};
