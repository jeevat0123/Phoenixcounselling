import { Observable, of, switchMap } from 'rxjs';
import { ApiService } from '../core/api.service';
import { TherapySession } from '../core/models';
import { practiceParts } from '../shared/labels';

/**
 * The session a quick note belongs to: today's unfinished one if there is one, so that a booked
 * session is not entered twice, otherwise a new one that starts now.
 */
export function todaysSession(api: ApiService, clientId: string): Observable<TherapySession> {
  const now = new Date();
  const today = practiceParts(now).date;
  return api.sessions(clientId).pipe(
    switchMap(({ items }) => {
      const found = items.find(
        (session) =>
          practiceParts(session.starts_at).date === today &&
          session.note_status === 'draft' &&
          session.attendance !== 'cancelled' &&
          session.attendance !== 'no_show',
      );
      return found
        ? of(found)
        : api.createSession(clientId, { starts_at: now.toISOString(), attendance: 'attended' });
    }),
  );
}
