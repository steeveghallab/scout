"use client";
import { useRouter } from "next/navigation";
import { authClient } from "../lib/auth-client";

export function SignOut({ label = "Sign out" }: { label?: string }) {
  const router = useRouter();
  async function signOut() {
    await authClient.signOut();
    router.push("/login");
    router.refresh();
  }
  return <button onClick={signOut}>{label}</button>;
}
