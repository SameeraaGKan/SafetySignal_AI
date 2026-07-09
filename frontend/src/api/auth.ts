import { apiClient } from "./client";
import type { User, UserRole } from "../lib/types";

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  name: string;
  role: UserRole;
  organization?: string;
  phone?: string;
}

export async function login(payload: LoginPayload): Promise<{ access_token: string; user: User }> {
  const { data } = await apiClient.post("/auth/login", payload);
  return data;
}

export async function register(payload: RegisterPayload): Promise<User> {
  const { data } = await apiClient.post("/auth/register", payload);
  return data;
}

export async function me(): Promise<User> {
  const { data } = await apiClient.get("/auth/me");
  return data;
}
