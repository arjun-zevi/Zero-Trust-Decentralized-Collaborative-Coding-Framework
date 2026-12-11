export type UserRole = "owner" | "collaborator";

export interface AuthUser {
  id: string;
  email: string;
  role: UserRole;
}