import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, catchError, map, of, switchMap, tap } from 'rxjs';
import { ApiService } from './api.service';
import { LoginResult, Me } from './models';

/** The step a half-finished sign-in is waiting for. */
export type PendingStep = 'code' | 'setup';

/** Who is signed in. Kept in memory only: nothing about the account is stored in the browser. */
@Injectable({ providedIn: 'root' })
export class AuthStore {
  private readonly api = inject(ApiService);

  readonly me = signal<Me | null>(null);
  readonly pending = signal<PendingStep | null>(null);
  readonly isAdmin = computed(() => this.me()?.role === 'admin');

  /** The signed-in user, asking the server if not yet known. */
  load(): Observable<Me | null> {
    const known = this.me();
    return known ? of(known) : this.refresh().pipe(catchError(() => of(null)));
  }

  refresh(): Observable<Me> {
    return this.api.me().pipe(tap((me) => this.me.set(me)));
  }

  signIn(email: string, password: string): Observable<LoginResult> {
    return this.api.login(email, password).pipe(
      tap((result) => {
        this.me.set(null);
        const step: PendingStep = result.mfa_setup_required ? 'setup' : 'code';
        this.pending.set(result.mfa_required ? step : null);
      }),
    );
  }

  verifyCode(code: string, trustDevice: boolean): Observable<Me> {
    return this.api.verifyCode(code, trustDevice).pipe(
      tap(() => this.pending.set(null)),
      switchMap(() => this.refresh()),
    );
  }

  confirmSetup(code: string): Observable<string[]> {
    return this.api.confirmSetup(code).pipe(
      tap(() => this.pending.set(null)),
      map((result) => result.recovery_codes),
    );
  }

  clear(): void {
    this.me.set(null);
    this.pending.set(null);
  }
}
