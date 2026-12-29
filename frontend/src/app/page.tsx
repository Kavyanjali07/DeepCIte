import { Desk } from "@/components/desk";

export default function Page() {
  return (
    <>
      <header className="masthead">
        <p className="brand">DeepCite</p>
      </header>
      <main>
        <Desk />
      </main>
      <footer className="footer">
        <p>Proof means the source says it, not that it is true.</p>
      </footer>
    </>
  );
}
