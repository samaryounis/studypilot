import { apiFetch, json } from "./client";
import type { Invite, SignupOut, SignupRequest, Usage } from "./types";

/** Makes an account with the invite code (no sign-in needed). */
export const signup = (body: SignupRequest) =>
  apiFetch<SignupOut>("/auth/signup", { method: "POST", body: json(body) });

export const getUsage = () => apiFetch<Usage>("/me/usage");

export const getInvite = () => apiFetch<Invite>("/admin/invite");
export const newInvite = () => apiFetch<Invite>("/admin/invite", { method: "POST" });
export const stopInvite = () => apiFetch<Invite>("/admin/invite", { method: "DELETE" });
