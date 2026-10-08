import { Password } from "@convex-dev/auth/providers/Password";
import { convexAuth } from "@convex-dev/auth/server";
import { ConvexError } from "convex/values";

// Email and password; only the admin adds a person (convex/people.ts), so sign-up is refused.
export const { auth, signIn, signOut, store, isAuthenticated } = convexAuth({
  providers: [
    Password({
      profile(params) {
        if (params.flow === "signUp") {
          throw new ConvexError("Sign-up is closed: the admin adds each person.");
        }
        return { email: params.email as string };
      },
    }),
  ],
});
