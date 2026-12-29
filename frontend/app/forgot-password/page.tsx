import type { Metadata } from "next";
import ForgotPasswordForm from "@/components/ForgotPasswordForm";
import PasswordPageFrame from "@/components/PasswordPageFrame";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return { title: t("Forgotten password"), robots: { index: false } };
}

export default async function ForgotPasswordPage({ searchParams }: { searchParams: Promise<{ for?: string }> }) {
  const t = await getT();
  const account = (await searchParams).for === "platform" ? "platform" : "salon";
  return (
    <PasswordPageFrame title={t("Forgotten password")}>
      <ForgotPasswordForm account={account} />
    </PasswordPageFrame>
  );
}
