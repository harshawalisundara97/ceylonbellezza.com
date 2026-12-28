"use client";

import { useRouter } from "next/navigation";
import { loginPlatformAdmin, PlatformApiError } from "@/lib/platformApi";
import { saveToken } from "@/lib/platformAuth";
import ConsoleLogin from "@/components/admin/ConsoleLogin";
import { STOCK } from "@/lib/images";

export default function PlatformLoginPage() {
  const router = useRouter();
  return (
    <ConsoleLogin
      eyebrow="Platform console"
      title="Marketplace admin"
      subtitle="Review partner requests and manage the salons listed on Ceylon Bellezza."
      imageSrc={STOCK.loginPlatform.src}
      imageAlt={STOCK.loginPlatform.alt}
      quote="Bringing Sri Lanka's best salons online, one listing at a time."
      forgotHref="/forgot-password?for=platform"
      onLogin={async (email, password) => {
        const session = await loginPlatformAdmin(email, password);
        saveToken(session.access_token);
        router.push(session.must_change_password ? "/platform/account" : "/platform");
      }}
      errorMessage={(err) => (err instanceof PlatformApiError ? err.message : "Couldn't reach the server. Check your connection and try again.")}
    />
  );
}
