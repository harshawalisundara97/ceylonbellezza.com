import { ReactNode } from "react";
import Footer from "./Footer";
import Header from "./Header";
import SkipLink from "./ui/SkipLink";

/** Header, content and footer of every public page. */
export default function SiteFrame({ children }: { children: ReactNode }) {
  return (
    <>
      <SkipLink />
      <Header />
      <main id="content" tabIndex={-1} className="outline-none">
        {children}
      </main>
      <Footer />
    </>
  );
}
