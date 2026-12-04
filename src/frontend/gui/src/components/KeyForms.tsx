import { useState, type FormEvent } from "react";
import { api } from "../api";
import { PROFILE_NOTES } from "../format";
import { useAction } from "../useAction";

const USER_ID_PATTERN = "[A-Za-z0-9][A-Za-z0-9_\\-]{0,63}";

export function CreateKeysForm({
  profiles,
  onCreated,
  primary = true,
}: {
  profiles: string[];
  onCreated: (userId: string) => void;
  primary?: boolean;
}) {
  const [userId, setUserId] = useState("");
  const [profile, setProfile] = useState(profiles[0] ?? "balanced");
  const generate = useAction(api.generateKeys);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const result = await generate.run(userId.trim(), profile);
    if (result) {
      setUserId("");
      onCreated(result.user_id);
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <label className="field">
        <span>User ID</span>
        <input
          value={userId}
          onChange={(e) => setUserId(e.target.value)}
          required
          pattern={USER_ID_PATTERN}
          maxLength={64}
          placeholder="e.g. rizal_13523063"
          autoComplete="off"
        />
        <small>Letters, digits, - and _. Sent to the server in the clear.</small>
      </label>
      <fieldset className="field">
        <legend>CKKS profile</legend>
        {profiles.map((name) => (
          <label key={name} className="choice">
            <input
              type="radio"
              name="profile"
              value={name}
              checked={profile === name}
              onChange={() => setProfile(name)}
            />
            <span>
              <strong>{name}</strong>
              <small>{PROFILE_NOTES[name] ?? ""}</small>
            </span>
          </label>
        ))}
      </fieldset>
      <button className={primary ? "btn btn-primary" : "btn"} disabled={generate.pending}>
        {generate.pending ? "Generating keys…" : "Generate keys"}
      </button>
      {generate.error && <p className="form-error" role="alert">{generate.error}</p>}
    </form>
  );
}

export function ImportKeysForm({ onImported }: { onImported: (userId: string) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const importKeys = useAction(api.importKeys);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    const result = await importKeys.run(file);
    if (result) onImported(result.user_id);
  }

  return (
    <form className="form" onSubmit={submit}>
      <label className="field">
        <span>Key bundle (.zip)</span>
        <input
          type="file"
          accept=".zip,application/zip"
          required
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
        <small>Exported earlier from this app. Contains the secret key.</small>
      </label>
      <button className="btn" disabled={importKeys.pending || !file}>
        {importKeys.pending ? "Checking keys…" : "Import keys"}
      </button>
      {importKeys.error && <p className="form-error" role="alert">{importKeys.error}</p>}
    </form>
  );
}
