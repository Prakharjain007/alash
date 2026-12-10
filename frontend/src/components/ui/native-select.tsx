"use client";

import { Select as SelectPrimitive } from "@base-ui/react/select";
import { CheckIcon, ChevronDownIcon } from "lucide-react";
import {
  Children,
  Fragment,
  isValidElement,
  useCallback,
  useImperativeHandle,
  useLayoutEffect,
  useRef,
  useState,
  type ComponentProps,
  type ReactNode,
} from "react";

import { cn } from "@/lib/utils";

type Option = { value: string; label: ReactNode; text: string; disabled: boolean };
type Group = { label: string | null; options: Option[] };

function textOf(node: ReactNode): string {
  if (node == null || typeof node === "boolean") return "";
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(textOf).join("");
  if (isValidElement<{ children?: ReactNode }>(node)) return textOf(node.props.children);
  return "";
}

/** Reads the `<option>` / `<optgroup>` children the call sites already pass. */
function readGroups(children: ReactNode): Group[] {
  const groups: Group[] = [{ label: null, options: [] }];
  const walk = (nodes: ReactNode, into: Group) => {
    Children.forEach(nodes, (child) => {
      if (!isValidElement<Record<string, unknown>>(child)) return;
      if (child.type === Fragment) return walk(child.props.children as ReactNode, into);
      if (child.type === "optgroup") {
        const group: Group = { label: String(child.props.label ?? ""), options: [] };
        groups.push(group);
        return walk(child.props.children as ReactNode, group);
      }
      if (child.type === "option") {
        const text = textOf(child.props.children as ReactNode);
        into.options.push({
          value: String(child.props.value ?? text),
          label: (child.props.children as ReactNode) ?? text,
          text,
          disabled: Boolean(child.props.disabled),
        });
      }
    });
  };
  walk(children, groups[0]!);
  return groups.filter((g) => g.options.length > 0);
}

const valueSetter = () => Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")?.set;

/**
 * The app's dropdown. Call sites keep writing `<NativeSelect>` with `<option>` children, `value`/`onChange`
 * or `{...form.register()}`; it renders the styled Studio Slate list (Base UI Select) and keeps a hidden
 * native `<select>` underneath, so forms, labels and tests still see a real select element.
 */
export function NativeSelect({
  className,
  children,
  id,
  value,
  defaultValue,
  disabled,
  ref,
  "aria-label": ariaLabel,
  "aria-describedby": describedBy,
  "aria-invalid": ariaInvalid,
  ...props
}: ComponentProps<"select">) {
  const native = useRef<HTMLSelectElement>(null);
  useImperativeHandle(ref, () => native.current as HTMLSelectElement);
  const groups = readGroups(children);
  const options = groups.flatMap((g) => g.options);
  const controlled = value !== undefined;
  const [current, setCurrent] = useState<string>(
    controlled ? String(value) : defaultValue !== undefined ? String(defaultValue) : (options[0]?.value ?? ""),
  );
  const shown = controlled ? String(value) : current;

  // Uncontrolled fields (react-hook-form register / reset) change the native value directly: follow it.
  const sync = useCallback(() => {
    if (native.current && native.current.value !== current) setCurrent(native.current.value);
  }, [current]);
  useLayoutEffect(sync);
  useLayoutEffect(() => {
    const el = native.current;
    if (!el) return;
    el.addEventListener("change", sync);
    return () => el.removeEventListener("change", sync);
  }, [sync]);

  function choose(next: string) {
    const el = native.current;
    if (!el || next === el.value) return;
    valueSetter()?.call(el, next);
    el.dispatchEvent(new Event("change", { bubbles: true }));
    setCurrent(next);
  }

  const selected = options.find((o) => o.value === shown);
  const dark = className?.includes("native-select--dark");

  return (
    <>
      <select
        {...props}
        ref={native}
        value={controlled ? value : undefined}
        defaultValue={controlled ? undefined : defaultValue}
        disabled={disabled}
        tabIndex={-1}
        aria-hidden
        className="sr-only"
      >
        {children}
      </select>
      <SelectPrimitive.Root
        value={shown}
        onValueChange={(next) => choose(String(next ?? ""))}
        disabled={disabled}
      >
        <SelectPrimitive.Trigger
          id={id}
          aria-label={ariaLabel}
          aria-describedby={describedBy}
          aria-invalid={ariaInvalid}
          className={cn(
            "group/select flex h-10 w-full min-w-0 cursor-pointer items-center justify-between gap-2 rounded-lg border pr-2.5 pl-3 text-left text-sm transition-colors outline-none",
            "focus-visible:border-ring focus-visible:ring-ring/50 focus-visible:ring-3 disabled:cursor-not-allowed disabled:opacity-50",
            dark
              ? "text-paper data-popup-open:border-champagne focus-visible:border-champagne focus-visible:ring-champagne/40 border-white/20 bg-white/8 hover:border-white/40 hover:bg-white/12"
              : "border-input bg-surface text-ink hover:border-burgundy data-popup-open:border-burgundy aria-invalid:border-danger",
            className?.replace("native-select--dark", ""),
          )}
        >
          <span className={cn("min-w-0 flex-1 truncate", !selected?.value && !dark && "text-ink-muted")}>
            {selected?.label ?? ""}
          </span>
          <ChevronDownIcon
            aria-hidden
            className={cn(
              "size-4 shrink-0 transition-transform duration-150 group-data-popup-open/select:rotate-180",
              dark ? "text-champagne" : "text-ink-soft",
            )}
          />
        </SelectPrimitive.Trigger>
        <SelectPrimitive.Portal>
          <SelectPrimitive.Positioner sideOffset={4} alignItemWithTrigger={false} className="isolate z-50">
            <SelectPrimitive.Popup className="border-line bg-popover text-popover-foreground shadow-overlay data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 max-h-[min(var(--available-height),22rem)] min-w-(--anchor-width) origin-(--transform-origin) overflow-y-auto rounded-xl border p-1.5 duration-100">
              <SelectPrimitive.List>
                {groups.map((group, index) => (
                  <SelectPrimitive.Group key={group.label ?? `g${index}`}>
                    {group.label ? (
                      <SelectPrimitive.GroupLabel className="text-caption text-ink-muted px-2.5 pt-2 pb-1 font-medium">
                        {group.label}
                      </SelectPrimitive.GroupLabel>
                    ) : null}
                    {group.options.map((option) => (
                      <SelectPrimitive.Item
                        key={option.value}
                        value={option.value}
                        disabled={option.disabled}
                        label={option.text}
                        className="text-ink data-highlighted:bg-champagne-subtle relative flex min-h-9 w-full cursor-default items-center gap-2 rounded-md py-2 pr-8 pl-2.5 text-sm outline-hidden select-none data-disabled:pointer-events-none data-disabled:opacity-50 data-selected:font-medium"
                      >
                        <SelectPrimitive.ItemText className="flex-1 whitespace-normal">
                          {option.label}
                        </SelectPrimitive.ItemText>
                        <SelectPrimitive.ItemIndicator className="text-burgundy absolute right-2.5 flex size-4 items-center justify-center">
                          <CheckIcon aria-hidden className="size-4" />
                        </SelectPrimitive.ItemIndicator>
                      </SelectPrimitive.Item>
                    ))}
                  </SelectPrimitive.Group>
                ))}
              </SelectPrimitive.List>
            </SelectPrimitive.Popup>
          </SelectPrimitive.Positioner>
        </SelectPrimitive.Portal>
      </SelectPrimitive.Root>
    </>
  );
}
