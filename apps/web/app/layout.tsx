import type { ReactNode } from "react";
import { ViewTransition } from "react";
import "./globals.css";
import "./v010.css";
import "./v011.css";
import "./engine.css";
import "./test-drive.css";
import "./pipeline.css";
import "./pipeline-board.css";
import "./gearbox.css";
import "./orchestrator.css";
import "./stats.css";
import "./cord.css";
import "./oilchange.css";
import "./rules.css";
import "./shadow.css";
import { Backdrop } from "./backdrop";
import { Eggs } from "./eggs";

export const metadata = {
  title: "REGEN · live",
  description: "The engine, watched live: what it's doing for you and what needs you.",
};

// Every page sits on the live neural field (backdrop.tsx) and navigations morph through React's ViewTransition:
// the page cross-fades, and elements that share a view-transition name (a job row and its submission header,
// a nav tab and its page title) morph into each other, so the pages read as one connected surface.
export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Backdrop />
        <Eggs />
        <ViewTransition default="page-swap">{children}</ViewTransition>
      </body>
    </html>
  );
}
