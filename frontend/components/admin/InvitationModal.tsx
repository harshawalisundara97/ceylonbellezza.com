"use client";

import { Copy } from "lucide-react";
import Button from "@/components/ui/Button";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";

/** What the API answers when someone is invited. */
export interface Invitation {
  invitation_link: string;
  email_sent: boolean;
}

interface InvitationModalProps {
  invitation: (Invitation & { email: string }) | null;
  title: string;
  onClose: () => void;
}

/** Shows the link with which an invited person chooses their password. It can't be shown again, only replaced. */
export default function InvitationModal({ invitation, title, onClose }: InvitationModalProps) {
  const { showToast } = useToast();

  async function copy() {
    try {
      await navigator.clipboard.writeText(invitation!.invitation_link);
      showToast("Link copied", "success");
    } catch {
      showToast("Couldn't copy. Select the link and copy it yourself.", "error");
    }
  }

  return (
    <Modal open={invitation !== null} onClose={onClose} title={title} footer={<Button onClick={onClose}>Done</Button>}>
      {invitation && (
        <div className="space-y-4 text-sm text-ink">
          <p>
            {invitation.email_sent ? "We emailed a link to " : "The email couldn't be sent. Send this link yourself to "}
            <strong>{invitation.email}</strong>. They choose their password with it, and can then sign in.
          </p>
          <Field label={invitation.email_sent ? "If it doesn't arrive, send them this link" : "Link"} htmlFor="invitation-link" hint="It works once, for 7 days. Give it to nobody else: whoever opens it chooses the password.">
            <div className="flex gap-2">
              <Input id="invitation-link" readOnly value={invitation.invitation_link} onFocus={(e) => e.target.select()} className="font-mono text-[13px]" />
              <Button variant="secondary" onClick={copy}><Copy className="h-3.5 w-3.5" aria-hidden /> Copy</Button>
            </div>
          </Field>
        </div>
      )}
    </Modal>
  );
}
