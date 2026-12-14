import Link from "next/link";

export default function NotFound() {
  return (
    <div className="grid min-h-[60vh] place-items-center text-center">
      <div>
        <p className="font-mono text-sm text-muted">404</p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">This page does not exist</h1>
        <Link href="/" className="mt-6 inline-block rounded-md border border-line px-4 py-2 text-sm hover:bg-raised">
          Back to overview
        </Link>
      </div>
    </div>
  );
}
