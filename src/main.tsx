import { createRoot } from "react-dom/client";
import "@fontsource-variable/inter";
import "@fontsource-variable/space-grotesk";
import App, { Boundary } from "./App";
createRoot(document.getElementById("root")!).render(
  <Boundary>
    <App />
  </Boundary>,
);
