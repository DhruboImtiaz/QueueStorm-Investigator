"use client";
import { useState } from "react";
import { Contrast, Monitor, Sun, Moon } from "lucide-react";
import Dialog from "./dialog";

const sizes = ["XS", "S", "M", "L", "XL"] as const;
const themes = [
  ["system", "System", Monitor],
  ["light", "Light", Sun],
  ["dark", "Dark", Moon],
] as const;

function save(key: string, value: string) {
  document.documentElement.dataset[key] = value;
  try {
    localStorage.setItem("qs-" + key, value);
  } catch {
    // The current page still reflects the preference if storage is disabled.
  }
}

export default function Appearance() {
  const [open, setOpen] = useState(false);
  const [size, setSize] = useState("L");
  const [theme, setTheme] = useState("system");
  return (
    <>
      <button
        className="icon-button"
        aria-label="Appearance"
        title="Appearance"
        aria-haspopup="dialog"
        onClick={() => {
          setSize(document.documentElement.dataset.size || "L");
          setTheme(document.documentElement.dataset.theme || "system");
          setOpen(true);
        }}
      >
        <Contrast size={19} />
      </button>
      {open && (
        <Dialog
          title="Appearance"
          close={() => setOpen(false)}
          className="appearance"
        >
          <fieldset>
            <legend>Theme</legend>
            <div className="segments">
              {themes.map(([key, name, Icon]) => (
                <button
                  key={key}
                  aria-pressed={theme === key}
                  onClick={() => {
                    save("theme", key);
                    setTheme(key);
                  }}
                >
                  <Icon size={17} />
                  {name}
                </button>
              ))}
            </div>
          </fieldset>
          <small>System follows your device’s color settings.</small>
          <fieldset>
            <legend>Font size</legend>
            <div className="segments">
              {sizes.map((value) => (
                <button
                  key={value}
                  aria-pressed={size === value}
                  onClick={() => {
                    save("size", value);
                    setSize(value);
                  }}
                >
                  {value}
                </button>
              ))}
            </div>
          </fieldset>
          <small>
            L is the original size. Changes apply across QueueStorm on this
            browser.
          </small>
        </Dialog>
      )}
    </>
  );
}
