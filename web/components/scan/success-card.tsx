"use client";

import { useRouter } from "next/navigation";
import { CheckIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { formatDate, formatMoney } from "@/lib/format";
import { useScan } from "./scan-provider";

export function SuccessCard() {
  const { receipt, reset } = useScan();
  const router = useRouter();

  return (
    <Card className="text-center">
      <span className="mx-auto my-4 grid size-10 place-items-center rounded-md border border-line text-ok">
        <CheckIcon className="size-5" />
      </span>
      <h2 role="status" className="text-base font-semibold tracking-tight">
        Receipt saved
      </h2>
      {receipt && (
        <p className="mt-1 text-sm text-muted tabular-nums">
          #{receipt.id} · {receipt.vendor} · {formatDate(receipt.date)} · {formatMoney(receipt.total, receipt.currency)}
        </p>
      )}
      <div className="mt-5 flex flex-wrap justify-center gap-3">
        <Button variant="primary" onClick={reset}>
          Scan another
        </Button>
        <Button
          onClick={() => {
            reset();
            router.push("/receipts");
          }}
        >
          View receipts
        </Button>
      </div>
    </Card>
  );
}
