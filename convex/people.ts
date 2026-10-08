import { createAccount, invalidateSessions, modifyAccountCredentials, retrieveAccount } from "@convex-dev/auth/server";
import { v } from "convex/values";
import { internal } from "./_generated/api";
import { internalAction, internalMutation, internalQuery } from "./_generated/server";

// Run by the admin only, from the command line with the deploy key: npx convex run people:add '{...}'.

export const add = internalAction({
  args: {
    email: v.string(),
    password: v.string(),
    role: v.union(v.literal("admin"), v.literal("person")),
    profile: v.string(),
  },
  handler: async (ctx, args) => {
    const profileId = await ctx.runQuery(internal.people.profileId, { name: args.profile });
    const { user } = await createAccount(ctx, {
      provider: "password",
      account: { id: args.email, secret: args.password },
      profile: { email: args.email },
    });
    await ctx.runMutation(internal.people.insert, { userId: user._id, role: args.role, profile: profileId });
  },
});

// A new password for a person; their open sessions are logged out.
export const setPassword = internalAction({
  args: { email: v.string(), password: v.string() },
  handler: async (ctx, args) => {
    const { user } = await retrieveAccount(ctx, { provider: "password", account: { id: args.email } });
    await modifyAccountCredentials(ctx, { provider: "password", account: { id: args.email, secret: args.password } });
    await invalidateSessions(ctx, { userId: user._id });
  },
});

export const profileId = internalQuery({
  args: { name: v.string() },
  handler: async (ctx, args) => {
    const profile = await ctx.db
      .query("profiles")
      .withIndex("by_name", (q) => q.eq("name", args.name))
      .unique();
    if (profile === null) {
      throw new Error(`No profile named ${args.name}`);
    }
    return profile._id;
  },
});

export const insert = internalMutation({
  args: {
    userId: v.id("users"),
    role: v.union(v.literal("admin"), v.literal("person")),
    profile: v.id("profiles"),
  },
  handler: async (ctx, args) => {
    const existing = await ctx.db
      .query("people")
      .withIndex("by_userId", (q) => q.eq("userId", args.userId))
      .unique();
    if (existing !== null) {
      throw new Error("This person already exists");
    }
    await ctx.db.insert("people", args);
  },
});
