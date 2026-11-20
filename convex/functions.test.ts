/// <reference types="vite/client" />
import { expect, test } from "vitest";

const modules = Object.keys(import.meta.glob("./*.ts"));

// Turso holds jobs and run state (requirements §6.5): Convex has no file of functions for them.
test("no job or run-state function", () => {
  expect(modules).not.toContain("./jobs.ts");
  expect(modules).not.toContain("./runState.ts");
});
