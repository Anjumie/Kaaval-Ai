"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { getToken, isTokenValid } from "@/lib/auth";

export default function HomePage() {
  const router = useRouter();

  useEffect(() => {
    const token = getToken();
    router.replace(isTokenValid(token) ? "/cases" : "/login");
  }, [router]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50">
      <p className="text-sm text-slate-600">Redirecting...</p>
    </div>
  );
}
