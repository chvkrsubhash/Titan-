import { FileDown, LayoutTemplate, Mails, MessageSquareText, Quote, Users, type LucideIcon } from "lucide-react";

/** The planet from the AkashaVyom Labs home page, in the same place and colours. What Titan does goes around it. */
const STARS = Array.from({ length: 130 }, (_, i) => ({
  x: (i * 97.3 + 31) % 750,
  y: (i * 61.7 + 17) % 600,
  r: i % 9 === 0 ? 1.1 : 0.6,
  o: 0.2 + ((i * 37) % 60) / 100,
}));
const DOTS = [[132, 496, 30], [560, 284, 28], [610, 214, 17], [561, 409, 18], [298, 487, 18], [171, 563, 18]] as const;
const SPOTS: [number, number, LucideIcon, string, string][] = [
  [31.7, 8, Users, "Write together", "#e07b1f"],
  [65, 8, FileDown, "Word and PDF", "#5b78e0"],
  [82, 49.7, MessageSquareText, "Comments", "#84cc16"],
  [65, 86, LayoutTemplate, "Layouts", "#3b7bff"],
  [31.7, 86, Mails, "Letters", "#14a394"],
  [15, 49.7, Quote, "Sources", "#9b5cf6"],
];

export function Planet() {
  return (
    <div className="planet" role="img" aria-label="Writing together, Word and PDF files, comments, layouts, letters and sources around your document">
      <svg viewBox="0 0 750 600" aria-hidden="true">
        <defs>
          <radialGradient id="pl-halo"><stop offset=".6" stopColor="#1746e0" stopOpacity=".6" /><stop offset=".78" stopColor="#1238b8" stopOpacity=".2" /><stop offset="1" stopColor="#1238b8" stopOpacity="0" /></radialGradient>
          <radialGradient id="pl-ball" cx=".62" cy=".64" r=".78"><stop offset=".45" stopColor="#030712" /><stop offset=".78" stopColor="#06143a" /><stop offset="1" stopColor="#1a4fd6" /></radialGradient>
          <linearGradient id="pl-rim" x1="205" y1="170" x2="500" y2="440" gradientUnits="userSpaceOnUse"><stop stopColor="#e3f6ff" /><stop offset=".22" stopColor="#5a9dff" /><stop offset=".5" stopColor="#2450e8" stopOpacity=".7" /><stop offset="1" stopColor="#2444b8" stopOpacity=".28" /></linearGradient>
          <linearGradient id="pl-side" x1="170" y1="100" x2="420" y2="350" gradientUnits="userSpaceOnUse"><stop stopColor="#fff" /><stop offset=".62" stopColor="#fff" stopOpacity="0" /></linearGradient>
          <linearGradient id="pl-orbit" x1="76" y1="0" x2="650" y2="0" gradientUnits="userSpaceOnUse"><stop stopColor="#3b7bff" /><stop offset=".5" stopColor="#e6f0ff" /><stop offset="1" stopColor="#3b7bff" /></linearGradient>
          <radialGradient id="pl-dot"><stop stopColor="#fff" /><stop offset=".14" stopColor="#fff" /><stop offset=".24" stopColor="#4db2ff" stopOpacity=".75" /><stop offset="1" stopColor="#1d6fe0" stopOpacity="0" /></radialGradient>
          <mask id="pl-lit"><circle cx="363" cy="298" r="194" fill="url(#pl-side)" /></mask>
          <filter id="pl-blur" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="9" /></filter>
          <filter id="pl-cloud"><feTurbulence type="fractalNoise" baseFrequency=".014 .02" numOctaves="4" seed="8" /><feColorMatrix values="0 0 0 0 .16  0 0 0 0 .4  0 0 0 0 1  1.9 0 0 0 -.72" /></filter>
        </defs>
        {STARS.map((s, i) => <circle key={i} cx={s.x} cy={s.y} r={s.r} fill="#dbeafe" opacity={s.o} />)}
        <circle cx="352" cy="284" r="318" fill="url(#pl-halo)" opacity=".75" />
        <circle cx="363" cy="298" r="197" fill="url(#pl-ball)" />
        <g mask="url(#pl-lit)"><rect x="160" y="95" width="406" height="406" filter="url(#pl-cloud)" opacity=".6" /></g>
        <circle cx="363" cy="298" r="197" fill="none" stroke="url(#pl-rim)" strokeWidth="13" filter="url(#pl-blur)" />
        <circle cx="363" cy="298" r="197" fill="none" stroke="url(#pl-rim)" strokeWidth="3.5" />
        <g fill="none">
          <ellipse cx="363" cy="298" rx="331" ry="112" transform="rotate(-31 363 298)" stroke="url(#pl-orbit)" strokeWidth="1.2" />
          <ellipse cx="363" cy="298" rx="270" ry="172" transform="rotate(-34 363 298)" stroke="#8fb4ff" strokeOpacity=".3" />
          <ellipse cx="363" cy="298" rx="368" ry="218" transform="rotate(-30 363 298)" stroke="#6f9dff" strokeOpacity=".38" strokeDasharray="2 5" />
        </g>
        {DOTS.map(([x, y, r], i) => <circle key={i} className="planet-dot" style={{ animationDelay: `${i * -1.3}s` }} cx={x} cy={y} r={r} fill="url(#pl-dot)" />)}
      </svg>
      <img src="/titan.svg" alt="" />
      {SPOTS.map(([x, y, Icon, name, color]) => (
        <span key={name} style={{ left: `${x}%`, top: `${y}%` }}>
          <i><Icon size={21} style={{ color }} /></i>
          <b>{name}</b>
        </span>
      ))}
    </div>
  );
}
