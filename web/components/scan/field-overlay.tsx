import type { FieldKey, LocatedField } from "@/lib/locate-fields";

const STYLE: Record<FieldKey, { label: string; color: string }> = {
  vendor: { label: "Vendor", color: "#7c3aed" },
  date: { label: "Date", color: "#0969da" },
  total: { label: "Total", color: "#1a7f37" },
};

export function FieldOverlay({ fields, scale }: { fields: LocatedField[]; scale: number }) {
  return (
    <ul aria-label="Fields found on the receipt" className="pointer-events-none absolute inset-0 overflow-hidden">
      {fields.map(({ key, value, rect }) => (
        <li
          key={key}
          style={{
            left: rect.x0 * scale - 3,
            top: rect.y0 * scale - 2,
            width: (rect.x1 - rect.x0) * scale + 6,
            height: (rect.y1 - rect.y0) * scale + 4,
            borderColor: STYLE[key].color,
            background: `${STYLE[key].color}1a`,
          }}
          className="absolute rounded-[3px] border"
        >
          <span className="sr-only">
            {STYLE[key].label}: {value}
          </span>
        </li>
      ))}
    </ul>
  );
}
