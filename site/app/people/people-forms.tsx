"use client";
// The people page's forms: add a person with a profile of config/profiles.yaml; each person's new password and
// delete (none for the admin's own login).
import { useActionState } from "react";
import type { PersonRow } from "../../lib/people";
import { addPersonAction, deletePersonAction, setPasswordAction } from "./actions";

export function AddPerson({ profiles }: { profiles: string[] }) {
  const [error, add, adding] = useActionState(addPersonAction, "");
  return (
    <form action={add} className="filters people-add">
      <div className="field"><label htmlFor="email">Email</label><input id="email" name="email" type="email" required /></div>
      <div className="field">
        <label htmlFor="password">Password</label>
        <input id="password" name="password" type="password" autoComplete="new-password" required />
      </div>
      <div className="field"><label htmlFor="name">Name</label><input id="name" name="name" required /></div>
      <div className="field">
        <label htmlFor="profile">Profile</label>
        <select id="profile" name="profile" required defaultValue="">
          <option value="" disabled>Choose</option>
          {profiles.map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
      </div>
      <button type="submit" className="clear-btn" disabled={adding}>Add</button>
      {error && <p role="alert" className="people-error">{error}</p>}
    </form>
  );
}

export function PersonActions({ person }: { person: PersonRow }) {
  const [passwordError, changePassword, changing] = useActionState(setPasswordAction, "");
  const [deleteError, remove, removing] = useActionState(deletePersonAction, "");
  const error = passwordError || deleteError;
  return (
    <div className="people-actions">
      <form action={changePassword}>
        <input type="hidden" name="userId" value={person.id} />
        <input name="password" type="password" autoComplete="new-password" placeholder="New password"
          aria-label={`New password of ${person.email}`} required />
        <button type="submit" className="clear-btn" disabled={changing}>Change password</button>
      </form>
      {!person.admin && (
        <form action={remove} onSubmit={(e) => { if (!confirm(`Delete ${person.email}?`)) e.preventDefault(); }}>
          <input type="hidden" name="userId" value={person.id} />
          <button type="submit" className="clear-btn" disabled={removing}>Delete</button>
        </form>
      )}
      {error && <p role="alert" className="people-error">{error}</p>}
    </div>
  );
}
