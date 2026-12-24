"use client"

import * as React from "react"
import { Search, X } from "lucide-react"

import { cn } from "@/lib/utils"

type SearchInputProps = Omit<React.ComponentProps<"input">, "type" | "value" | "onChange"> & {
  value: string
  onValueChange: (value: string) => void
}

/**
 * The one search box: a pill with the search icon inside and a clear button once something is typed.
 * Escape clears it too. Always typed as entered (never Start Case). Width comes from `className`.
 */
function SearchInput({ value, onValueChange, className, onKeyDown, ...props }: SearchInputProps) {
  const ref = React.useRef<HTMLInputElement>(null)
  return (
    <div data-slot="search-input" className={cn("relative w-full", className)}>
      <Search
        aria-hidden
        className="text-ink-muted pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2"
      />
      <input
        ref={ref}
        type="search"
        autoComplete="off"
        spellCheck={false}
        value={value}
        onChange={(e) => onValueChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Escape" && value) {
            e.preventDefault()
            onValueChange("")
          }
          onKeyDown?.(e)
        }}
        className="border-input bg-surface text-ink placeholder:text-ink-muted hover:border-line-strong focus-visible:border-ring focus-visible:ring-ring/50 h-11 w-full min-w-0 rounded-full border pr-10 pl-10 text-base shadow-card transition-[border-color,box-shadow] outline-none focus-visible:ring-3 md:h-10 md:text-sm [&::-webkit-search-cancel-button]:hidden"
        {...props}
      />
      {value ? (
        <button
          type="button"
          aria-label="Clear search"
          onClick={() => {
            onValueChange("")
            ref.current?.focus()
          }}
          className="text-ink-muted hover:text-ink hover:bg-surface-sunken focus-visible:ring-ring/50 absolute top-1/2 right-1.5 flex size-8 -translate-y-1/2 items-center justify-center rounded-full transition-colors outline-none focus-visible:ring-3"
        >
          <X aria-hidden className="size-4" />
        </button>
      ) : null}
    </div>
  )
}

export { SearchInput }
