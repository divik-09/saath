import { useEffect, useRef, useState } from "react";
import { anonId, api, track, type Config, type Me, type Pool } from "../api";
import { TripRow } from "../components/TripRow";

declare global {
  interface Window { google?: any } // eslint-disable-line @typescript-eslint/no-explicit-any
}

/** Ask the server which variant this visitor is in. The answer never changes for a given browser. */
function useExperiment(experiment: string): string | null {
  const [variant, setVariant] = useState<string | null>(null);
  useEffect(() => {
    api<{ variant: string }>("/experiments/expose", "POST", { experiment, anon_id: anonId() })
      .then((r) => setVariant(r.variant))
      .catch(() => setVariant("control"));
  }, [experiment]);
  return variant;
}

function GoogleButton({ clientId, onCredential }: { clientId: string; onCredential: (c: string) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const render = () => {
      window.google.accounts.id.initialize({ client_id: clientId, callback: (r: { credential: string }) => onCredential(r.credential) });
      window.google.accounts.id.renderButton(ref.current, { theme: "filled_black", size: "large", shape: "pill", text: "continue_with" });
    };
    if (window.google?.accounts) return render();
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.onload = render;
    document.head.appendChild(script);
  }, [clientId, onCredential]);
  return <div ref={ref} onClick={() => track("signin_click")} />;
}

export default function Landing({ config, onSignedIn }: { config: Config; onSignedIn: (me: Me) => void }) {
  const variant = useExperiment("landing_preview");
  const [board, setBoard] = useState<Pool[] | null>(null);
  const [error, setError] = useState("");
  const [devEmail, setDevEmail] = useState("");

  useEffect(() => { if (variant) track("landing_view", { variant }); }, [variant]);
  useEffect(() => {
    if (variant === "preview") api<Pool[]>("/board").then(setBoard).catch(() => setBoard([]));
  }, [variant]);

  const signIn = (path: string, body: object) =>
    api<Me>(path, "POST", { ...body, anon_id: anonId() }).then(onSignedIn).catch((e: Error) => setError(e.message));

  const domain = config.allowed_domains[0];
  return (
    <main className="shell stack-lg">
      <div className="brand"><img src="/icon.svg" alt="" />Saath</div>

      <section className="hero">
        <h1>Share the cab from campus.</h1>
        <p className="muted">
          Say when you are leaving for the airport or station. Saath finds BITS Goa students going the same way, and you split the fare.
        </p>
      </section>

      {variant === "preview" && board && (
        <section className="stack">
          <h3>Leaving soon</h3>
          {board.length > 0 ? (
            <div className="board">{board.slice(0, 5).map((p) => <TripRow key={p.id} pool={p} config={config} />)}</div>
          ) : (
            <div className="board"><p className="empty">No trips posted yet. Sign in and post the first one.</p></div>
          )}
          {board.length > 5 && <p className="muted small">and {board.length - 5} more. Sign in to see them all and join one.</p>}
        </section>
      )}

      {variant === "control" && (
        <ol className="steps">
          <li>Post your trip: where to, and the window you can leave in.</li>
          <li>Join a cab that fits, or get an alert when someone matches yours.</li>
          <li>Message each other on WhatsApp, book one cab, split the fare.</li>
        </ol>
      )}

      <section className="signin">
        {config.google_client_id && <GoogleButton clientId={config.google_client_id} onCredential={(credential) => signIn("/auth/google", { credential })} />}
        {domain && <p className="muted small">Only @{domain} accounts can sign in, so everyone here is from campus.</p>}
        {error && <p className="error" role="alert">{error}</p>}

        {config.dev_login && (
          <div className="card stack" style={{ width: "100%" }}>
            <label>
              Development sign-in <span className="hint">Shown only when DEV_LOGIN is on. Never enable it in production.</span>
              <input type="email" value={devEmail} onChange={(e) => setDevEmail(e.target.value)} placeholder={`you@${domain ?? "example.com"}`} />
            </label>
            <button className="btn quiet" onClick={() => signIn("/auth/dev", { email: devEmail, name: devEmail.split("@")[0] })}>Sign in as this user</button>
          </div>
        )}
      </section>
    </main>
  );
}
