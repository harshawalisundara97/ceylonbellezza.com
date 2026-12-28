import type { Metadata } from "next";
import ForgotPasswordForm from "@/components/ForgotPasswordForm";
import PasswordPageFrame from "@/components/PasswordPageFrame";

export const metadata: Metadata = { title: "Forgotten password", robots: { index: false } };

export default async function ForgotPasswordPage({ searchParams }: { searchParams: Promise<{ for?: string }> }) {
  const account = (await searchParams).for === "platform" ? "platform" : "salon";
  return (
    <PasswordPageFrame title="Forgotten password">
      <ForgotPasswordForm account={account} />
    </PasswordPageFrame>
  );
}
