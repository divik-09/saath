import { useState } from "react";
import { api, type Me } from "../api";

export default function Onboarding({ me, onDone }: { me: Me; onDone: (me: Me) => void }) {
  const [name, setName] = useState(me.name);
  const [phone, setPhone] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const save = () => {
    setSaving(true);
    api<Me>("/me", "PATCH", { name, phone }).then(onDone).catch((e: Error) => { setError(e.message); setSaving(false); });
  };

  return (
    <main className="shell stack-lg">
      <div className="brand"><img src="/icon.svg" alt="" />Saath</div>
      <div className="stack">
        <h2>One thing before you ride</h2>
        <p className="muted">People sharing a cab with you need a way to reach you. Your number is shown only to students in the same cab.</p>
      </div>
      <div className="stack">
        <label>Your name<input value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" /></label>
        <label>
          WhatsApp number
          <input value={phone} onChange={(e) => setPhone(e.target.value)} inputMode="tel" autoComplete="tel" placeholder="98765 43210" />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="btn" onClick={save} disabled={saving || !name.trim() || !phone.trim()}>Save and continue</button>
      </div>
    </main>
  );
}
