import { useEffect, useId, useRef, useState } from "react";
import type { CatalogGroup } from "../config/profile-options";
import { Icon } from "./ui";

export function ProfileSelect({
  label,
  singular,
  catalog,
  value,
  onChange,
  min = 0,
  max,
}: {
  label: string;
  singular: string;
  catalog: CatalogGroup[];
  value: string[];
  onChange: (value: string[]) => void;
  min?: number;
  max: number;
}) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const key = (text: string) => text.trim().toLocaleLowerCase();
  const selected = new Set(value.map(key));
  const matched = catalog.flatMap((group) =>
    group.items
      .filter(
        (item) => !selected.has(key(item)) && key(item).includes(key(query)),
      )
      .map((item) => ({ label: item, group: group.label, custom: false })),
  );
  const custom = query.trim();
  if (
    custom &&
    !selected.has(key(custom)) &&
    !catalog.some((group) =>
      group.items.some((item) => key(item) === key(custom)),
    )
  )
    matched.push({ label: custom, group: "Your own entry", custom: true });
  const expanded = open && value.length < max;
  const focused = matched[Math.min(active, Math.max(0, matched.length - 1))];
  useEffect(() => {
    if (expanded)
      document
        .getElementById(`${id}-option-${active}`)
        ?.scrollIntoView({ block: "nearest" });
  }, [expanded, id, active, query, value.length]);
  function add(item: string) {
    if (value.length >= max || selected.has(key(item))) return;
    onChange([...value, item.trim()]);
    setQuery("");
    setActive(0);
    input.current?.focus();
  }
  return (
    <div
      className="profile-select"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
    >
      <div className="row between wrap">
        <label htmlFor={id}>{label}</label>
        <span className="metadata" aria-live="polite">
          {value.length} / {max} selected
        </span>
      </div>
      <div
        className="selected-bubbles"
        aria-label={`Selected ${label.toLowerCase()}`}
      >
        {value.map((item) => (
          <span className="selection-bubble" key={key(item)}>
            {item}
            <button
              type="button"
              aria-label={`Remove ${singular} ${item}`}
              onClick={() =>
                onChange(value.filter((entry) => key(entry) !== key(item)))
              }
            >
              <Icon name="close" size={14} />
            </button>
          </span>
        ))}
        {!value.length && (
          <span className="field-help">Your selections will appear here.</span>
        )}
      </div>
      <div className="profile-select-input">
        <input
          id={id}
          ref={input}
          role="combobox"
          aria-expanded={expanded}
          aria-autocomplete="list"
          aria-controls={expanded ? `${id}-options` : undefined}
          aria-activedescendant={
            expanded && focused
              ? `${id}-option-${matched.indexOf(focused)}`
              : undefined
          }
          aria-describedby={`${id}-help`}
          autoComplete="off"
          maxLength={64}
          value={query}
          placeholder={
            value.length >= max
              ? "Selection limit reached"
              : `Search or add a ${singular}…`
          }
          disabled={value.length >= max}
          onFocus={() => setOpen(true)}
          onClick={() => setOpen(true)}
          onChange={(event) => {
            setQuery(event.target.value);
            setActive(0);
            setOpen(true);
          }}
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              event.preventDefault();
              setOpen(false);
            }
            if (event.key === "ArrowDown" || event.key === "ArrowUp") {
              event.preventDefault();
              setOpen(true);
              setActive((old) =>
                Math.max(
                  0,
                  Math.min(
                    matched.length - 1,
                    old +
                      (event.key === "ArrowDown" && open
                        ? 1
                        : event.key === "ArrowUp"
                          ? -1
                          : 0),
                  ),
                ),
              );
            }
            if (event.key === "Enter") {
              event.preventDefault();
              if (expanded && focused) add(focused.label);
              else setOpen(true);
            }
          }}
        />
        {expanded && (
          <div
            className="profile-options"
            role="listbox"
            id={`${id}-options`}
            aria-label={`${label} suggestions`}
          >
            {[...new Set(matched.map((item) => item.group))].map((group) => (
              <div key={group} role="group" aria-label={group}>
                <p className="option-group-heading">{group}</p>
                {matched
                  .filter((item) => item.group === group)
                  .map((item) => {
                    const index = matched.indexOf(item);
                    return (
                      <button
                        key={item.label}
                        type="button"
                        role="option"
                        aria-selected={false}
                        id={`${id}-option-${index}`}
                        className={focused === item ? "highlighted" : ""}
                        tabIndex={-1}
                        onMouseDown={(event) => event.preventDefault()}
                        onClick={() => add(item.label)}
                      >
                        {item.custom ? (
                          <>
                            <Icon name="plus" size={16} />
                            Add “{item.label}” to your profile
                          </>
                        ) : (
                          item.label
                        )}
                      </button>
                    );
                  })}
              </div>
            ))}
            {!matched.length && (
              <p className="field-help">
                Already selected. Try another {singular}.
              </p>
            )}
          </div>
        )}
      </div>
      <p className="field-help" id={`${id}-help`}>
        {min
          ? `Choose ${min}–${max} ${label.toLowerCase()}. `
          : `Choose up to ${max} ${label.toLowerCase()}. `}
        Search suggestions or type your own and select Add. Custom entries stay
        in your profile.
      </p>
    </div>
  );
}
