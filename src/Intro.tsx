import { useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowRight, FileDown, Mails, MessageSquareText, Quote, ScrollText, Users } from "lucide-react";
import { Planet } from "./Planet";
import { api, templates } from "./store";
import "./intro.css";

const COMPANY = "https://akashavyomlabs.vercel.app";
const PARTS = [
  [ScrollText, "Write on real pages", "See the page as it will print, with margins, headers, footers, tables, pictures and equations."],
  [FileDown, "Open and save Word files", "Bring in a .docx and go on writing. Save your document as Word, PDF, web page or text."],
  [Users, "Write together", "Share a document with a teammate and see each other type. You choose who can only read, comment or edit."],
  [MessageSquareText, "Review and go back", "Comment on a sentence, suggest changes, compare two versions and bring an older one back."],
  [Quote, "Contents and sources", "Make a table of contents, cross-references, endnotes and citations for reports and studies."],
  [Mails, "One letter, many people", "Load names from a CSV file and Titan writes a letter for each person."],
] as const;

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
  const parts = useRef<HTMLElement>(null);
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
              <img src="/titan.svg" alt="" width={32} height={32} />
              Titan
            </a>
            <nav aria-label="Account">
              <a href="#sign-in" className={"intro-btn quiet" + (step === "in" ? " spare" : "")}>Sign in</a>
              <a href="#create-account" className={"intro-btn blue" + (step === "up" ? " spare" : "")}>Create account</a>
            </nav>
          </div>
        </header>
        {step === "home" && (
          <section className="intro-wide intro-hero">
            <div>
              <h1>Write documents, <em>alone or together</em></h1>
              <p>Reports, letters and assignments on real pages, right in your browser. Opens and saves Word files.</p>
              <div className="intro-row">
                <button className="intro-btn blue big" disabled={busy} onClick={() => start("Blank document")}>
                  Start writing <ArrowRight size={17} />
                </button>
                <a className="intro-btn line big" href="#create-account">Create account</a>
              </div>
              <p className="intro-hint">Writing needs no account. Your document stays in this browser.</p>
              {error && <p role="alert" className="intro-error">{error}</p>}
              <button className="intro-link" onClick={() => parts.current?.scrollIntoView({ behavior: "smooth" })}>
                See what it does
              </button>
            </div>
            <Planet />
          </section>
        )}
      </div>

      <main>
        {step === "home" ? (
          <div className="intro-wide intro-body">
            <section ref={parts}>
              <h2>What you can do with Titan</h2>
              <div className="intro-parts">
                {PARTS.map(([Icon, name, text]) => (
                  <div key={name}>
                    <i><Icon size={19} /></i>
                    <h3>{name}</h3>
                    <p>{text}</p>
                  </div>
                ))}
              </div>
            </section>
            <section className="intro-split">
              <div>
                <h2>The page comes first</h2>
                <p>Your document stays in the middle. The tools wait at the side until you need them.</p>
              </div>
              <img src="/editor.webp" width={1280} height={800} loading="lazy" alt="A project proposal open in Titan, with the tools on the left and the headings on the right" />
            </section>
            <section>
              <h2>Start with a ready layout</h2>
              <div className="intro-layouts">
                {Object.keys(templates).filter((t) => t !== "Blank document").map((t) => (
                  <button key={t} disabled={busy} onClick={() => start(t)}>{t}</button>
                ))}
              </div>
            </section>
          </div>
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
          <span>Titan is made by <a href={COMPANY + "/"}>AkashaVyom Labs</a></span>
          <nav aria-label="Company">
            <a href={COMPANY + "/privacy/"}>Privacy</a>
            <a href={COMPANY + "/terms/"}>Terms</a>
            <a href={COMPANY + "/contact/"}>Contact</a>
          </nav>
        </div>
      </div>
    </div>
  );
}
