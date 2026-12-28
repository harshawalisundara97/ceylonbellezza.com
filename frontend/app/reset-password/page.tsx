import type { Metadata } from "next";
import PasswordPageFrame from "@/components/PasswordPageFrame";
import ResetPasswordForm from "@/components/ResetPasswordForm";

export const metadata: Metadata = { title: "Choose a new password", robots: { index: false } };

export default function ResetPasswordPage() {
  return (
    <PasswordPageFrame title="Choose a new password">
      <ResetPasswordForm />
    </PasswordPageFrame>
  );
}
