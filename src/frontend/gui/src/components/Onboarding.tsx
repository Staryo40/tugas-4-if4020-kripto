import { CreateKeysForm, ImportKeysForm } from "./KeyForms";

export function Onboarding({
  profiles,
  onReady,
}: {
  profiles: string[];
  onReady: (userId: string) => void;
}) {
  return (
    <section className="onboarding">
      <div className="onboarding-intro">
        <h1>Set up an account on this device</h1>
        <p>
          Your keys are generated here and the secret key never leaves this device. The server gets
          the public key and the relinearization key, and computes your balance and bills on
          encrypted numbers only.
        </p>
      </div>
      <div className="onboarding-options">
        <div className="panel">
          <h2>New account</h2>
          <CreateKeysForm profiles={profiles} onCreated={onReady} />
        </div>
        <div className="panel panel-quiet">
          <h2>I already have keys</h2>
          <ImportKeysForm onImported={onReady} />
        </div>
      </div>
    </section>
  );
}
