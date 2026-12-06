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

export type ClientStatus = 'enquiry' | 'active' | 'paused' | 'closed';
export type SessionMode = 'in_person' | 'online' | 'phone';
export type Attendance = 'scheduled' | 'attended' | 'cancelled' | 'no_show';
export type NoteStatus = 'draft' | 'signed';

export interface ClientSummary {
  id: string;
  code: string;
  full_name: string;
  preferred_name: string | null;
  phone: string;
  status: ClientStatus;
  risk_flag: boolean;
  tags: string[];
}

export interface ClientRow extends ClientSummary {
  last_session_at: string | null;
  next_session_at: string | null;
}

export interface Client extends ClientSummary {
  email: string | null;
  date_of_birth: string | null;
  gender: string | null;
  guardian_name: string | null;
  guardian_phone: string | null;
  emergency_name: string | null;
  emergency_phone: string | null;
  emergency_relation: string | null;
  referral_source: string | null;
  presenting_concerns: string | null;
  risk_details: string | null;
  closed_at: string | null;
  closed_reason: string | null;
  ai_consent: boolean;
  ai_consent_at: string | null;
  ai_consent_scope: string | null;
}

/** What can be sent when creating or changing a client. */
export type ClientInput = Partial<
  Omit<Client, 'id' | 'code' | 'closed_at' | 'closed_reason' | 'ai_consent_at'>
>;

export interface ClientQuery {
  q?: string;
  status?: ClientStatus;
  flagged?: boolean;
  page?: number;
}

export interface TherapySession {
  id: string;
  client_id: string;
  session_number: number;
  starts_at: string;
  duration_minutes: number;
  mode: SessionMode;
  attendance: Attendance;
  note_status: NoteStatus;
}

/** What can be sent when creating or changing a session. */
export type SessionInput = Partial<
  Pick<TherapySession, 'starts_at' | 'duration_minutes' | 'mode' | 'attendance'>
>;

/** The text of a session note, as saved while it is a draft. */
export interface NoteText {
  client_shared: string | null;
  observations: string | null;
  interventions: string | null;
  plan_homework: string | null;
  risk_concern: boolean;
}

export interface Addendum {
  id: string;
  body: string;
  created_by_id: string;
  created_at: string;
}

export interface SessionNote extends NoteText {
  id: string;
  therapy_session_id: string;
  status: NoteStatus;
  version: number;
  signed_at: string | null;
  updated_at: string;
  addenda: Addendum[];
}

export interface DaySession {
  session_id: string;
  client_id: string;
  client_code: string;
  client_name: string;
  risk_flag: boolean;
  session_number: number;
  starts_at: string;
  duration_minutes: number;
  mode: SessionMode;
  attendance: Attendance;
  note_status: NoteStatus;
}

export interface Today {
  date: string;
  next: DaySession | null;
  today: DaySession[];
  drafts: ItemList<DaySession>;
  flagged: ItemList<ClientSummary>;
  follow_ups: ItemList<{ client: ClientSummary; last_session_at: string | null }>;
}
