import { useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowRight, FileDown, LayoutTemplate, Mails, MessageSquareText, Quote, ScrollText, Users } from "lucide-react";
import { Planet } from "./Planet";
import { api, templates } from "./store";
import "./intro.css";

const COMPANY = "https://akashavyomlabs.vercel.app";
const PARTS = [
  [ScrollText, "Write on real pages", "See the page as it will print, with margins, headers, footers, tables, pictures and equations.", "#2563eb"],
  [FileDown, "Open and save Word files", "Bring in a .docx and go on writing. Save your document as Word, PDF, web page or text.", "#0d8f82"],
  [Users, "Write together", "Share a document with a teammate and see each other type. You choose who can only read, comment or edit.", "#d97316"],
  [MessageSquareText, "Review and go back", "Comment on a sentence, suggest changes, compare two versions and bring an older one back.", "#65a30d"],
  [Quote, "Contents and sources", "Make a table of contents, cross-references, endnotes and citations for reports and studies.", "#8b4fe0"],
  [Mails, "One letter, many people", "Load names from a CSV file and Titan writes a letter for each person.", "#4a63c9"],
] as const;

const FOOT: [string, [string, string][]][] = [
  ["Titan", [["Sign in", "#sign-in"], ["Create account", "#create-account"]]],
  ["Company", [["About Us", "/about/"], ["Newsroom", "/newsroom/"], ["Contact", "/contact/"]]],
  ["Products", [["Products", "/products/"], ["Workspace", "/workspace/"], ["Product Updates", "/updates/"]]],
  ["Legal & Trust", [["Privacy Policy", "/privacy/"], ["Terms and Conditions", "/terms/"], ["Security Centre", "/security/"]]],
];

type Step = "home" | "in" | "up";
const stepNow = (): Step =>
  location.hash === "#sign-in" ? "in" : location.hash === "#create-account" ? "up" : "home";

export function Intro({
  write,
  signedIn,
}: {
  write: (template: string) => Promise<void>;
  signedIn: (email: string) => void;
}) {
  const [step, setStep] = useState(stepNow),
    [busy, setBusy] = useState(false),
    [slow, setSlow] = useState(false),
    [error, setError] = useState("");
  const parts = useRef<HTMLElement>(null),
    layouts = useRef<HTMLElement>(null);
  const show = (to: typeof parts) =>
    to.current?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  useEffect(() => {
    const move = () => {
      setStep(stepNow());
      setError("");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", move);
    return () => window.removeEventListener("hashchange", move);
  }, []);

  const run = async (work: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    setError("");
    const timer = setTimeout(() => setSlow(true), 4000);
    try {
      await work();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    } finally {
      clearTimeout(timer);
      setSlow(false);
    }
  };
  const start = (template: string) => run(() => write(template));
  const send = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    void run(async () => {
      const user = await api(step === "up" ? "/auth/register" : "/auth/login", "POST", data);
      signedIn(user.email);
    });
  };

  return (
    <div className="intro">
      <div className={step === "home" ? "intro-navy intro-stars" : "intro-navy"}>
        <header>
          <div className="intro-wide">
            <a href="/" className="intro-brand">
              <img src="/titan.svg" alt="" width={38} height={38} />
              Titan
            </a>
            {step === "home" && (
              <nav aria-label="On this page" className="intro-menu">
                <button onClick={() => show(parts)}>Features</button>
                <button onClick={() => show(layouts)}>Layouts</button>
                <a href={COMPANY + "/workspace/"}>Workspace</a>
                <a href={COMPANY + "/"}>AkashaVyom Labs</a>
              </nav>
            )}
            <nav aria-label="Account">
              <a href="#sign-in" className={"intro-btn quiet" + (step === "in" ? " spare" : "")}>Sign in</a>
              <a href="#create-account" className={"intro-btn blue" + (step === "up" ? " spare" : "")}>Create account</a>
            </nav>
          </div>
        </header>
        {step === "home" && (
          <section className="intro-wide intro-hero">
            <div>
              <h1><span>Write documents, </span><em>alone or together</em></h1>
              <p>Reports, letters and assignments on real pages, right in your browser. Opens and saves Word files.</p>
              <div className="intro-row">
                <button className="intro-btn blue big" disabled={busy} onClick={() => start("Blank document")}>
                  Start writing <ArrowRight size={17} />
                </button>
                <a className="intro-btn line big" href="#create-account">Create account</a>
                <button className="intro-link" onClick={() => show(parts)}>See features →</button>
              </div>
              <p className="intro-hint">Writing needs no account. Your document stays in this browser.</p>
              {error && <p role="alert" className="intro-error">{error}</p>}
            </div>
            <Planet />
          </section>
        )}
      </div>

      <main>
        {step === "home" ? (
          <>
            <section ref={parts} className="intro-wide intro-band">
              <h2>What you can do with Titan</h2>
              <div className="intro-parts">
                {PARTS.map(([Icon, name, text, color]) => (
                  <div key={name}>
                    <Icon size={30} style={{ color }} aria-hidden="true" />
                    <h3>{name}</h3>
                    <p>{text}</p>
                  </div>
                ))}
              </div>
            </section>
            <div className="intro-line">
              <div className="intro-wide intro-band">
                <h2>See how it works</h2>
                <section className="intro-split">
                  <div>
                    <h3>The page comes first</h3>
                    <p>Your document stays in the middle. The tools wait at the side until you need them.</p>
                    <button className="intro-link" disabled={busy} onClick={() => start("Blank document")}>Start writing →</button>
                  </div>
                  <img src="/editor.webp" width={1280} height={800} loading="lazy" alt="A project proposal open in Titan, with the tools on the left and the headings on the right" />
                </section>
                <section className="intro-split turned" ref={layouts}>
                  <div>
                    <h3>Start with a ready layout</h3>
                    <p>Pick one and it opens in Titan, ready for you to fill in.</p>
                  </div>
                  <div className="intro-panel">
                    <LayoutTemplate size={36} aria-hidden="true" />
                    <div>
                      {Object.keys(templates).filter((t) => t !== "Blank document").map((t) => (
                        <button key={t} disabled={busy} onClick={() => start(t)}>{t}</button>
                      ))}
                    </div>
                  </div>
                </section>
              </div>
            </div>
            <div className="intro-line intro-grey">
              <section className="intro-wide intro-band">
                <h2>Use it your way</h2>
                <div className="intro-parts intro-pair">
                  <div>
                    <h3>Without an account</h3>
                    <p>Start writing at once. Your document stays in this browser.</p>
                    <button className="intro-link" disabled={busy} onClick={() => start("Blank document")}>Write without an account →</button>
                  </div>
                  <div>
                    <h3>With an account</h3>
                    <p>Open your documents on any device and share them.</p>
                    <a className="intro-link" href="#create-account">Create your account →</a>
                  </div>
                </div>
              </section>
            </div>
            <section className="intro-wide intro-band intro-ask">
              <h2>Questions about Titan</h2>
              <a className="intro-link" href={COMPANY + "/contact/"}>Contact AkashaVyom Labs →</a>
            </section>
          </>
        ) : (
          <div className="intro-center">
            <div className="intro-card">
              <h1>{step === "up" ? "Create your account" : "Sign in"}</h1>
              <p>{step === "up" ? "Open your documents on any device and share them." : "Welcome back to Titan."}</p>
              <form key={step} onSubmit={send}>
                <label>
                  Email
                  <input name="email" type="email" required autoComplete="email" />
                </label>
                <label>
                  Password
                  <input
                    name="password"
                    type="password"
                    minLength={10}
                    required
                    autoComplete={step === "up" ? "new-password" : "current-password"}
                  />
                  {step === "up" && <small>At least 10 characters</small>}
                </label>
                {error && <p role="alert" className="intro-error">{error}</p>}
                <button className="intro-btn blue big" disabled={busy}>
                  {busy ? "Please wait…" : step === "up" ? "Create account" : "Sign in"}
                </button>
                {slow && <p role="status" className="intro-hint">The server is waking up. This can take up to a minute.</p>}
              </form>
              <p className="intro-other">
                {step === "up" ? "Already have an account? " : "New here? "}
                <a href={step === "up" ? "#sign-in" : "#create-account"}>{step === "up" ? "Sign in" : "Create an account"}</a>
              </p>
            </div>
          </div>
        )}
      </main>

      <div className="intro-foot" role="contentinfo">
        <div className="intro-wide">
          <div className="intro-cols">
            {FOOT.map(([title, links]) => (
              <nav key={title} aria-label={title}>
                <strong>{title}</strong>
                {links.map(([name, to]) => <a key={name} href={to.startsWith("#") ? to : COMPANY + to}>{name}</a>)}
              </nav>
            ))}
          </div>
          <p>Titan is made by <a href={COMPANY + "/"}>AkashaVyom Labs</a></p>
        </div>
      </div>
    </div>
  );
}
