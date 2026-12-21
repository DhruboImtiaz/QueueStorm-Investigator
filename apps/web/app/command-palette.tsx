import { useEffect, useRef, useState } from "react";
import { ArrowRight, Search, type LucideIcon } from "lucide-react";
import Dialog from "./dialog";

export type Command = {
  label: string;
  hint: string;
  icon: LucideIcon;
  run: () => void;
};

export default function CommandPalette({
  commands,
  disabled,
}: {
  commands: Command[];
  disabled: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const results = commands.filter((c) =>
    (c.label + " " + c.hint).toLowerCase().includes(query.trim().toLowerCase()),
  );
  const active = Math.max(0, Math.min(index, results.length - 1));

  function show() {
    setQuery("");
    setIndex(0);
    setOpen(true);
  }
  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if (
        !(event.metaKey || event.ctrlKey) ||
        event.key.toLowerCase() !== "k" ||
        event.altKey ||
        event.shiftKey ||
        event.isComposing
      )
        return;
      if (!open && (disabled || document.querySelector("dialog[open]"))) return;
      event.preventDefault();
      if (event.repeat) return;
      if (open) setOpen(false);
      else show();
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, [open, disabled]);
  useEffect(() => {
    if (open) input.current?.focus();
  }, [open]);
  useEffect(() => {
    list.current?.children[active]?.scrollIntoView({ block: "nearest" });
  }, [active, query, open]);

  function choose(command: Command) {
    setOpen(false);
    if (!disabled) command.run();
  }

  return (
    <>
      <button
        className="palette-trigger"
        title="Quick search (⌘K or Ctrl+K)"
        aria-label="Quick search"
        aria-haspopup="dialog"
        aria-keyshortcuts="Meta+k Control+k"
        disabled={disabled}
        onClick={show}
      >
        <Search size={17} />
        <span>Quick search</span>
        <kbd>⌘ / Ctrl K</kbd>
      </button>
      {open && (
        <Dialog
          title="Quick search"
          className="palette"
          close={() => setOpen(false)}
        >
          <input
            ref={input}
            type="text"
            role="combobox"
            aria-label="Search pages, actions and tickets"
            aria-expanded="true"
            aria-autocomplete="list"
            aria-controls="commands"
            aria-activedescendant={
              results.length ? "command-" + active : undefined
            }
            placeholder="Search pages, actions and tickets"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setIndex(0);
            }}
            onKeyDown={(e) => {
              if (e.nativeEvent.isComposing || !results.length) return;
              if (e.key === "Enter") {
                e.preventDefault();
                choose(results[active]);
              }
              if (e.key === "ArrowDown" || e.key === "ArrowUp") {
                e.preventDefault();
                setIndex(
                  (active + (e.key === "ArrowDown" ? 1 : -1) + results.length) %
                    results.length,
                );
              }
            }}
          />
          <div id="commands" role="listbox" aria-label="Results" ref={list}>
            {results.map(({ label, hint, icon: Icon }, i) => (
              <button
                key={label}
                role="option"
                id={"command-" + i}
                aria-selected={active === i}
                tabIndex={-1}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => choose(results[i])}
              >
                <Icon size={18} />
                <span>
                  {label}
                  <small>{hint}</small>
                </span>
                <ArrowRight size={15} />
              </button>
            ))}
          </div>
          <small role="status">
            {results.length
              ? "↑ ↓ to navigate · Enter to open · Esc to close"
              : "No matches. Try a page name or ticket ID."}
          </small>
        </Dialog>
      )}
    </>
  );
}
