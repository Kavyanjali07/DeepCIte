import { Desk } from "@/components/desk";

export default function Page() {
  return (
    <>
      <header className="masthead">
        <p className="brand">Quotebound</p>
      </header>
      <main>
        <Desk />
      </main>
      <footer className="footer">
        <p>
          “Supported” means the source says it. It does not mean the claim is true. AI writes these reports, so check
          the sources before you rely on them.
        </p>
      </footer>
    </>
  );
}
