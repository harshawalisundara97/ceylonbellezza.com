"use client";

import { useRouter } from "next/navigation";
import AccountPanel from "@/components/admin/AccountPanel";
import { adminFetch } from "@/lib/adminApi";
import { clearToken, saveToken } from "@/lib/adminAuth";

export default function SalonAccountPage() {
  const router = useRouter();
  return (
    <AccountPanel
      request={adminFetch}
      saveToken={saveToken}
      onPasswordChanged={() => router.push("/admin")}
      onSignedOut={() => {
        clearToken();
        router.push("/admin/login");
      }}
    />
  );
}
