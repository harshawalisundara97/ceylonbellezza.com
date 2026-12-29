import type { Metadata } from "next";
import PasswordPageFrame from "@/components/PasswordPageFrame";
import ResetPasswordForm from "@/components/ResetPasswordForm";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return { title: t("Choose a new password"), robots: { index: false } };
}

export default async function ResetPasswordPage() {
  const t = await getT();
  return (
    <PasswordPageFrame title={t("Choose a new password")}>
      <ResetPasswordForm />
    </PasswordPageFrame>
  );
}
