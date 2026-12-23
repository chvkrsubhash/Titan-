import type { LucideIcon } from "lucide-react";

export function Logo({ wordmark = false }: { wordmark?: boolean }) {
  return (
    <span className="titan-brand">
      <img
        className="titan-logo"
        src="/titan.svg"
        alt={wordmark ? "" : "Titan, a product of AkashaVyom Labs"}
      />
      {wordmark && (
        <span>
          <b>Titan</b>
          <small>by AkashaVyom Labs</small>
        </span>
      )}
    </span>
  );
}

export type RailItem = { id: string; label: string; icon: LucideIcon };

/** Side navigation of the editor. One section opens beside it at a time. */
export function Rail({
  items,
  current,
  pick,
  home,
}: {
  items: RailItem[];
  current: string;
  pick: (id: string) => void;
  home: () => void;
}) {
  return (
    <nav className="rail" aria-label="Tools">
      <button className="railhome" onClick={home} aria-label="All documents" title="All documents">
        <Logo />
      </button>
      <div className="railitems">
        {items.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            className={id === current ? "current" : ""}
            aria-pressed={id === current}
            onClick={() => pick(id)}
          >
            <Icon size={19} strokeWidth={1.7} />
            <span>{label}</span>
          </button>
        ))}
      </div>
    </nav>
  );
}
