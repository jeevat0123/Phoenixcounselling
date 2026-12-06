/** Shapes returned by the API. See docs/admin/api.md. */
export type Role = 'admin' | 'counsellor';

export interface Me {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  mfa_enabled: boolean;
  must_change_password: boolean;
  recovery_codes_left: number;
  idle_seconds_left: number;
}

export interface LoginResult {
  mfa_required: boolean;
  mfa_setup_required: boolean;
}

export interface TrustedDevice {
  id: string;
  label: string;
  created_at: string;
  last_used_at: string;
  expires_at: string;
}

export interface ItemList<T> {
  items: T[];
  total: number;
}
