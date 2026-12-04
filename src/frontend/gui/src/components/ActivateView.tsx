import { api, type ActivateResult } from "../api";
import { useAction } from "../useAction";

export function ActivateView({
  userId,
  profile,
  onActivated,
}: {
  userId: string;
  profile: string;
  onActivated: (result: ActivateResult) => void;
}) {
  const activate = useAction(api.activate);

  async function handleActivate() {
    const result = await activate.run(userId);
    if (result) onActivated(result);
  }

  return (
    <section className="activate">
      <h1>
        Activate <span className="user-id">{userId}</span> on the server
      </h1>
      <p>
        The keys for this account are on this device, but the server doesn't know the account yet.
        Activating sends:
      </p>
      <ul className="sent-list">
        <li>
          <strong>Sent</strong>
          <span>
            The {profile} parameters, the public key, the relinearization key, and a starting
            balance of 0 encrypted on this device.
          </span>
        </li>
        <li>
          <strong>Kept here</strong>
          <span>The secret key.</span>
        </li>
      </ul>
      <button className="btn btn-primary" onClick={handleActivate} disabled={activate.pending}>
        {activate.pending ? "Encrypting and sending…" : "Activate account"}
      </button>
      {activate.error && <p className="form-error" role="alert">{activate.error}</p>}
    </section>
  );
}
