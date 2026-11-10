"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "בדיקת תלוש" },
  { href: "/chat", label: "שאלות על החוזה" },
];

export default function Header() {
  const pathname = usePathname();

  return (
    <header className="border-b border-stone-200 bg-white/80 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-4xl items-center justify-between px-6">
        <Link href="/" className="flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-700 text-sm font-bold text-white">
            ₪
          </span>
          <span className="font-semibold tracking-tight">בודק תלושים</span>
        </Link>

        <nav className="flex gap-1 text-sm">
          {LINKS.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className={
                pathname === link.href
                  ? "rounded-lg bg-stone-100 px-3 py-2 font-medium text-stone-900"
                  : "rounded-lg px-3 py-2 text-stone-500 hover:text-stone-900"
              }
            >
              {link.label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
