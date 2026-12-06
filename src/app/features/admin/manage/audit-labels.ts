import { AuditEntry } from '../core/models';

/** What each kind of access log entry means. The names come from the API. */
export const ACTION_LABELS: Record<string, string> = {
  'login.succeeded': 'Signed in',
  'login.failed': 'Sign-in failed',
  logout: 'Signed out',
  'password.changed': 'Changed their password',
  'mfa.changed': 'Changed authenticator or devices',
  'user.created': 'Created an account',
  'user.updated': 'Changed an account',
  'client.viewed': 'Opened a client file',
  'client.created': 'Added a client',
  'client.updated': 'Changed a client file',
  'client.closed': 'Closed a file',
  'client.reopened': 'Reopened a file',
  'client.deleted': 'Deleted a client for good',
  'session.created': 'Added a session',
  'session.updated': 'Changed a session',
  'note.viewed': 'Opened a note',
  'note.updated': 'Saved a note',
  'note.signed': 'Signed a note',
  'addendum.created': 'Added an addendum',
};

const words = (text: string) => text.replaceAll('_', ' ');

/** The short codes stored with an entry, in words. Field names only, never their values. */
export function describeDetail(detail: AuditEntry['detail']): string {
  const fields: string[] = [];
  const rest: string[] = [];
  for (const [key, value] of Object.entries(detail)) {
    if (key.startsWith('fields_')) {
      fields.push(...String(value).split(',').map(words));
    } else {
      rest.push(`${words(key)}: ${words(String(value))}`);
    }
  }
  return [...(fields.length ? [`fields: ${fields.join(', ')}`] : []), ...rest].join(' · ');
}
