import { lazy, Suspense, useEffect, useState } from "react";
import { Intro } from "./Intro";
import { LoadingScreen } from "./LoadingScreen";
import { api, localDocs, newDoc, persist } from "./store";

const loadApp = () => import("./App");
const App = lazy(loadApp);

/** Who used Titan last in this browser: "account", "guest", or nothing for a new visitor. */
const KEY = "titan.visitor";
export const remember = (who: "account" | "guest") => {
  try {
    localStorage.setItem(KEY, who);
  } catch {
    /* storage is off */
  }
};
const visitor = () => {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
};

/**
 * New visitors see the intro page. It needs no server, so it opens at once, also while the server is waking up.
 * People who used Titan before, and people with a link to a document, go straight to their work.
 */
export function Start() {
  const [show, setShow] = useState<"wait" | "intro" | "app">("wait"),
    // undefined: ask the server who this is. "": a guest, no need to ask.
    [email, setEmail] = useState<string>();
  const enter = (who?: string) => {
    if (who !== undefined) remember(who ? "account" : "guest");
    if (location.hash) history.replaceState(null, "", location.pathname + location.search);
    setEmail(who);
    setShow("app");
  };
  useEffect(() => {
    let active = true;
    (async () => {
      const link = new URLSearchParams(location.search).has("doc"),
        who = visitor();
      if (link || who === "account") return enter();
      if (who === "guest") return enter("");
      const docs = await localDocs().catch(() => []);
      if (!active) return;
      if (docs.length) return enter();
      setShow("intro");
      // Get the editor ready, and look for a sign-in from before this page existed.
      void loadApp().catch(() => {});
      api("/me").then((me) => active && !location.hash && enter(me.email)).catch(() => {});
    })();
    return () => {
      active = false;
    };
  }, []);
  if (show === "wait") return <LoadingScreen />;
  if (show === "intro")
    return (
      <Intro
        signedIn={enter}
        write={async (template) => {
          const doc = await persist(newDoc(template), "");
          sessionStorage.setItem("last:", doc.id);
          enter("");
        }}
      />
    );
  return (
    <Suspense fallback={<LoadingScreen />}>
      <App known={email} />
    </Suspense>
  );
}
