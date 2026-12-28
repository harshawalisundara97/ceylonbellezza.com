"use client";

import { useRouter } from "next/navigation";
import { loginSalonAdmin, AdminApiError } from "@/lib/adminApi";
import { saveToken } from "@/lib/adminAuth";
import ConsoleLogin from "@/components/admin/ConsoleLogin";
import { STOCK } from "@/lib/images";

export default function AdminLoginPage() {
  const router = useRouter();
  return (
    <ConsoleLogin
      eyebrow="Salon console"
      title="Welcome back"
      subtitle="Sign in to manage today's appointments, your team and your salon page."
      imageSrc={STOCK.loginSalon.src}
      imageAlt={STOCK.loginSalon.alt}
      quote="Every appointment, every chair, every client, in one calm place."
      forgotHref="/forgot-password"
      onLogin={async (email, password) => {
        const session = await loginSalonAdmin(email, password);
        saveToken(session.access_token);
        router.push(session.must_change_password ? "/admin/account" : "/admin");
      }}
      errorMessage={(err) => (err instanceof AdminApiError ? err.message : "Couldn't reach the server. Check your connection and try again.")}
    />
  );
}
