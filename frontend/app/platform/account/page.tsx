"use client";

import { useRouter } from "next/navigation";
import AccountPanel from "@/components/admin/AccountPanel";
import { platformFetch } from "@/lib/platformApi";
import { clearToken, saveToken } from "@/lib/platformAuth";

export default function PlatformAccountPage() {
  const router = useRouter();
  return (
    <AccountPanel
      request={platformFetch}
      saveToken={saveToken}
      onPasswordChanged={() => router.push("/platform")}
      onSignedOut={() => {
        clearToken();
        router.push("/platform/login");
      }}
    />
  );
}
