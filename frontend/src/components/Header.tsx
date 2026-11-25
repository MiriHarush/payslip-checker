import Link from "next/link";
import { GITHUB_URL } from "@/lib/constants";

export default function Header() {
  return (
    <header className="border-b border-stone-200 bg-white/80 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-4xl items-center justify-between px-6">
        <Link href="/" className="flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-700 text-sm font-bold text-white">
            ₪
          </span>
          <span className="font-semibold tracking-tight">בודק תלושים</span>
        </Link>

        <a
          href={GITHUB_URL}
          target="_blank"
          rel="noreferrer"
          className="rounded-lg px-3 py-2 text-sm text-stone-500 transition hover:text-stone-900"
        >
          הקוד ב-GitHub
        </a>
      </div>
    </header>
  );
}
