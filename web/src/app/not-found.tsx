import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto max-w-md px-6 py-24 text-center">
      <h1 className="text-lg font-semibold">Page not found</h1>
      <Link href="/" className="mt-4 inline-block text-sm text-brand-700 hover:underline">
        Back to your courses
      </Link>
    </main>
  );
}
