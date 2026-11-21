import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { getAuth } from "../lib/auth";
import { SignOut } from "./sign-out";

export default async function Home() {
  const session = await getAuth().api.getSession({ headers: await headers() });
  if (!session) redirect("/login");
  return (
    <main>
      <p>Signed in as {session.user.email}</p>
      <SignOut />
    </main>
  );
}
