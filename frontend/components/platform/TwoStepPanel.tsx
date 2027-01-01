"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Button from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import { useToast } from "@/components/ui/Toast";
import { platformFetch } from "@/lib/platformApi";
import { saveToken } from "@/lib/platformAuth";
import type { SignInResult } from "@/lib/session";

interface State {
  on: boolean;
  recovery_codes_left: number;
}

interface Setup {
  key: string;
  address: string;
  picture: string;
  setup_token: string;
}

const post = <T,>(path: string, body?: object) =>
  platformFetch<T>(`/auth/two-step/${path}`, { method: "POST", body: body && JSON.stringify(body) });

/** Turning two-step sign-in on and off. Operators need it before the console opens. */
export default function TwoStepPanel() {
  const router = useRouter();
  const { showToast } = useToast();
  const [state, setState] = useState<State | null>(null);
  const [setup, setSetup] = useState<Setup | null>(null);
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null);
  const [turningOff, setTurningOff] = useState(false);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [working, setWorking] = useState(false);

  useEffect(() => {
    platformFetch<State>("/auth/two-step").then(setState, (err) => setError(err.message));
  }, []);

  async function attempt(action: () => Promise<void>) {
    setError(null);
    setWorking(true);
    try {
      await action();
      setCode("");
      setPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "That didn't work. Please try again.");
    } finally {
      setWorking(false);
    }
  }

  const start = () => attempt(async () => setSetup(await post<Setup>("start")));

  const confirm = () =>
    attempt(async () => {
      const done = await post<SignInResult & { recovery_codes: string[] }>("confirm", { setup_token: setup?.setup_token, code });
      saveToken(done.access_token);
      setSetup(null);
      setRecoveryCodes(done.recovery_codes);
      setState({ on: true, recovery_codes_left: done.recovery_codes.length });
    });

  const turnOff = () =>
    attempt(async () => {
      saveToken((await post<SignInResult>("off", { password, code })).access_token);
      setTurningOff(false);
      setState({ on: false, recovery_codes_left: 0 });
    });

  async function copyCodes() {
    try {
      await navigator.clipboard.writeText(recoveryCodes!.join("\n"));
      showToast("Recovery codes copied", "success");
    } catch {
      showToast("We couldn't copy them. Please write them down.", "error");
    }
  }

  const submit = (action: () => void) => (event: React.FormEvent) => {
    event.preventDefault();
    action();
  };

  const codeField = (hint?: string) => (
    <Field label="Code from the app" htmlFor="two-step-code" hint={hint}>
      <Input id="two-step-code" autoComplete="one-time-code" required maxLength={30} value={code} onChange={(e) => setCode(e.target.value)} />
    </Field>
  );

  return (
    <Card>
      <CardHeader
        title="Two-step sign-in"
        description="Signing in needs your password and a code from an authenticator app on your phone, such as Google Authenticator."
      />
      <div className="mt-5 space-y-4">
        {error && <p className="rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger" role="alert">{error}</p>}

        {recoveryCodes ? (
          <>
            <p className="text-sm text-ink">
              <strong className="font-semibold">Save these recovery codes now.</strong> They are shown only once. If you lose your phone, each one signs you in once. Keep them
              somewhere other than your phone.
            </p>
            <ul aria-label="Recovery codes" className="grid gap-x-6 gap-y-1.5 rounded-sm border border-line bg-surface p-4 font-mono text-sm text-ink sm:grid-cols-2">
              {recoveryCodes.map((recoveryCode) => <li key={recoveryCode}>{recoveryCode}</li>)}
            </ul>
            <div className="flex flex-wrap gap-3">
              <Button variant="secondary" onClick={copyCodes}>Copy codes</Button>
              <Button onClick={() => router.push("/platform")}>I have saved them</Button>
            </div>
          </>
        ) : setup ? (
          <form className="space-y-4" onSubmit={submit(confirm)}>
            <p className="text-sm text-ink">Scan this picture with the app, then type the code it shows.</p>
            {/* eslint-disable-next-line @next/next/no-img-element -- made by the API, nothing to optimise */}
            <img src={setup.picture} alt="QR code for your authenticator app" className="h-48 w-48 rounded-sm border border-line" />
            <p className="text-[13px] text-taupe">
              On this phone already? <a href={setup.address} className="text-ink underline underline-offset-4">Open the app</a>. Or type this key into it:{" "}
              <span className="break-all font-mono text-ink">{setup.key}</span>
            </p>
            {codeField()}
            <Button type="submit" loading={working}>Turn on</Button>
          </form>
        ) : state?.on ? (
          <>
            <p className="text-sm text-ink">
              It is on. {state.recovery_codes_left} recovery {state.recovery_codes_left === 1 ? "code" : "codes"} left.
            </p>
            {turningOff ? (
              <form className="space-y-4" onSubmit={submit(turnOff)}>
                <Field label="Your password" htmlFor="two-step-password">
                  <Input id="two-step-password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
                </Field>
                {codeField("A recovery code works too.")}
                <div className="flex flex-wrap gap-3">
                  <Button type="submit" loading={working}>Remove this phone</Button>
                  <Button variant="secondary" onClick={() => setTurningOff(false)}>Keep it</Button>
                </div>
              </form>
            ) : (
              <>
                <p className="text-[13px] text-taupe">For a new phone or new recovery codes, remove this one and set it up again. Until then the console stays closed.</p>
                <Button variant="secondary" onClick={() => setTurningOff(true)}>Set up again</Button>
              </>
            )}
          </>
        ) : (
          state && (
            <>
              <p className="text-sm text-ink">It is not set up yet. The rest of the console opens when it is.</p>
              <Button onClick={start} loading={working}>Set it up</Button>
            </>
          )
        )}
      </div>
    </Card>
  );
}
