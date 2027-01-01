"use client";

import { useRouter } from "next/navigation";
import { loginPlatformAdmin, PlatformApiError, sendOperatorCode } from "@/lib/platformApi";
import { saveToken } from "@/lib/platformAuth";
import ConsoleLogin from "@/components/admin/ConsoleLogin";
import { STOCK } from "@/lib/images";
import type { SignInResult } from "@/lib/session";

export default function PlatformLoginPage() {
  const router = useRouter();

  function enter(session: SignInResult) {
    saveToken(session.access_token);
    router.push(session.must_change_password || session.must_set_up_two_step ? "/platform/account" : "/platform");
  }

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
        const result = await loginPlatformAdmin(email, password);
        if (result.code_token === null) return enter(result);
        const { code_token } = result;
        return async (code) => enter(await sendOperatorCode(code_token, code));
      }}
      errorMessage={(err) => (err instanceof PlatformApiError ? err.message : "Couldn't reach the server. Check your connection and try again.")}
    />
  );
}
