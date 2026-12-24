import { createRoot } from "react-dom/client";
import "@fontsource-variable/inter";
import "@fontsource-variable/space-grotesk";
import "./style.css";
import "./theme.css";
import { Boundary } from "./Boundary";
import { Start } from "./Start";
createRoot(document.getElementById("root")!).render(
  <Boundary>
    <Start />
  </Boundary>,
);
