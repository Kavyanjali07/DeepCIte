import "@fontsource-variable/newsreader";
import "@fontsource-variable/public-sans";
import "./globals.css";

import type { Metadata, Viewport } from "next";

const description = "Ask a question and get a report where every claim is tied to an exact quote from its source.";

export const metadata: Metadata = {
  title: "Quotebound",
  description,
  openGraph: { title: "Quotebound", description, type: "website" },
};

export const viewport: Viewport = { themeColor: "#f4f0e6" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
