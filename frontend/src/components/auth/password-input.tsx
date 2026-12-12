"use client";

import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";
import { Input, type InputProps } from "@/components/ui/input";

export function PasswordInput(props: InputProps) {
  const [visible, setVisible] = useState(false);
  return (
    <Input
      {...props}
      type={visible ? "text" : "password"}
      rightAdornment={
        <button
          type="button"
          onClick={() => setVisible((value) => !value)}
          aria-label={(visible ? "Hide " : "Show ") + (props.label?.toLowerCase() ?? "password")}
          aria-pressed={visible}
          className="inline-flex size-7 cursor-pointer items-center justify-center rounded-md text-muted hover:bg-surface-subtle hover:text-navy"
        >
          {visible ? <EyeOff className="size-4" aria-hidden="true" /> : <Eye className="size-4" aria-hidden="true" />}
        </button>
      }
    />
  );
}
