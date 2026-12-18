import { Input } from "@workspace/ui/components/input";
import { useState } from "react";

import { paiseToInput, parseRupeesToPaise } from "@/lib/money";

interface Props {
  id: string;
  /** Integer paise, or undefined when empty or not yet valid. */
  value: number | undefined;
  onChange: (paise: number | undefined) => void;
  onBlur?: () => void;
  "aria-invalid"?: boolean;
  "aria-describedby"?: string | undefined;
}

/**
 * Takes rupees as text with at most two decimals and reports integer paise. The text is local
 * state seeded once from `value`; give the component a key when the entity changes.
 */
export function MoneyInput({ id, value, onChange, onBlur, ...aria }: Props) {
  const [text, setText] = useState(value === undefined ? "" : paiseToInput(value));
  const invalid = text.trim() !== "" && parseRupeesToPaise(text) === null;
  return (
    <div className="relative">
      <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-sm text-muted-foreground">₹</span>
      <Input
        id={id}
        inputMode="decimal"
        autoComplete="off"
        className="pl-7 tabular-nums"
        value={text}
        onBlur={onBlur}
        {...aria}
        aria-invalid={aria["aria-invalid"] || invalid}
        onChange={(e) => {
          setText(e.target.value);
          onChange(parseRupeesToPaise(e.target.value) ?? undefined);
        }}
      />
    </div>
  );
}
