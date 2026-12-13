"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { AppShell, useCurrentRole } from "@/components/AppShell";
import { DataClassBadge, formatTimestamp } from "@/components/Badges";
import { api, ApiError } from "@/lib/api";
import type { CaseCreatePayload, CaseItem, DataClass } from "@/lib/types";

function CasesContent() {
  const role = useCurrentRole();
  const canCreate = role === "admin" || role === "investigator";

  const [cases, setCases] = useState<CaseItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [dataClass, setDataClass] = useState<DataClass>("unknown");
  const [tz, setTz] = useState("Asia/Kolkata");
  const [dateOrder, setDateOrder] = useState<"dd/mm" | "mm/dd">("dd/mm");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  const loadCases = useCallback(async () => {
    setError(null);
    try {
      const data = await api<CaseItem[]>("/api/v1/cases/");
      setCases(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load cases");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCases();
  }, [loadCases]);

  async function handleCreateCase(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreateError(null);
    setCreating(true);

    const payload: CaseCreatePayload = {
      title: title.trim() || undefined,
      description: description.trim() || undefined,
      data_class: dataClass,
      tz: tz.trim() || "Asia/Kolkata",
      settings: { dateOrder },
    };

    try {
      const created = await api<CaseItem>("/api/v1/cases/", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setCases((prev) => [created, ...prev]);
      setTitle("");
      setDescription("");
      setDataClass("unknown");
    } catch (err) {
      setCreateError(
        err instanceof ApiError ? err.message : "Failed to create case"
      );
    } finally {
      setCreating(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Cases</h1>
          <p className="text-sm text-slate-600">
            Assigned investigation cases with data classification and custody scope.
          </p>
        </div>
        <button
          type="button"
          onClick={loadCases}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100"
        >
          Refresh
        </button>
      </div>

      {canCreate && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 className="text-base font-semibold text-slate-900">Create New Case</h2>
          <form onSubmit={handleCreateCase} className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="case-title" className="block text-xs font-medium text-slate-700">
                Title
              </label>
              <input
                id="case-title"
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Intake batch 01"
                className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="case-data-class" className="block text-xs font-medium text-slate-700">
                Data Classification
              </label>
              <select
                id="case-data-class"
                value={dataClass}
                onChange={(e) => setDataClass(e.target.value as DataClass)}
                className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
              >
                <option value="unknown">unknown (default)</option>
                <option value="synthetic">synthetic</option>
                <option value="real">real</option>
              </select>
            </div>

            <div>
              <label htmlFor="case-tz" className="block text-xs font-medium text-slate-700">
                Timezone
              </label>
              <input
                id="case-tz"
                type="text"
                value={tz}
                onChange={(e) => setTz(e.target.value)}
                className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="case-date-order" className="block text-xs font-medium text-slate-700">
                Export Date Order
              </label>
              <select
                id="case-date-order"
                value={dateOrder}
                onChange={(e) => setDateOrder(e.target.value as "dd/mm" | "mm/dd")}
                className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
              >
                <option value="dd/mm">dd/mm (day first)</option>
                <option value="mm/dd">mm/dd (month first)</option>
              </select>
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="case-description" className="block text-xs font-medium text-slate-700">
                Description (optional)
              </label>
              <input
                id="case-description"
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Brief intake notes"
                className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
              />
            </div>

            {createError && (
              <div
                role="alert"
                className="sm:col-span-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800"
              >
                {createError}
              </div>
            )}

            <div className="sm:col-span-2 flex justify-end">
              <button
                type="submit"
                disabled={creating}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
              >
                {creating ? "Creating..." : "Create Case"}
              </button>
            </div>
          </form>
        </section>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          {error}
        </div>
      )}

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-600">Loading cases...</div>
        ) : cases.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-600">
            No assigned cases yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Case #</th>
                  <th className="px-4 py-3">Title</th>
                  <th className="px-4 py-3">Data Class</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Timezone</th>
                  <th className="px-4 py-3">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {cases.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-900">
                      <Link
                        href={`/cases/${item.id}`}
                        className="text-sky-700 underline-offset-2 hover:underline"
                      >
                        {item.case_number}
                      </Link>
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-900">
                      <Link href={`/cases/${item.id}`} className="hover:underline">
                        {item.title || "Untitled Case"}
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      <DataClassBadge value={item.data_class} />
                    </td>
                    <td className="px-4 py-3 text-slate-700 capitalize">{item.status}</td>
                    <td className="px-4 py-3 text-slate-600">{item.tz}</td>
                    <td className="px-4 py-3 text-slate-600">
                      {formatTimestamp(item.created_at, item.tz)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

export default function CasesPage() {
  return (
    <AppShell>
      <CasesContent />
    </AppShell>
  );
}
