import type { Metadata } from "next";
import { Heebo } from "next/font/google";
import DemoBanner from "@/components/DemoBanner";
import Header from "@/components/Header";
import "./globals.css";

// Heebo has Hebrew letters; next/font downloads it at build time and serves it locally
const heebo = Heebo({ subsets: ["hebrew", "latin"] });

export const metadata: Metadata = {
  title: "בודק תלושי שכר",
  description: "הסבר על כל שורה בתלוש, השוואה לחוזה ולחוק, וזיהוי פערים",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    // dir="rtl": the whole site reads right-to-left
    <html lang="he" dir="rtl">
      <body className={`${heebo.className} min-h-screen bg-stone-50 text-stone-900 antialiased`}>
        <DemoBanner />
        <Header />
        <main className="mx-auto max-w-4xl px-6 py-12">{children}</main>
      </body>
    </html>
  );
}
