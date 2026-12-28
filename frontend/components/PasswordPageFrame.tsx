import { ReactNode } from "react";
import Header from "./Header";
import Footer from "./Footer";

/** Plain page around the forgotten-password and new-password forms. */
export default function PasswordPageFrame({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main>
      <Header />
      <div className="mx-auto min-h-[60vh] max-w-md px-5 py-14 sm:py-20">
        <h1 className="font-serif text-[2.4rem] font-semibold leading-none text-ink">{title}</h1>
        {children}
      </div>
      <Footer />
    </main>
  );
}
