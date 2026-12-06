import { Injectable, inject } from '@angular/core';
import { Router } from '@angular/router';
import { ApiService } from './api.service';
import { AuthStore } from './auth.store';
import { ToastService } from './toast.service';

/** Ending a session, whoever decides it: the person, the idle timer or the server. */
@Injectable({ providedIn: 'root' })
export class SessionService {
  private readonly api = inject(ApiService);
  private readonly auth = inject(AuthStore);
  private readonly router = inject(Router);
  private readonly toasts = inject(ToastService);

  signOut(): void {
    // The screen is cleared even if the server cannot be told; its own idle limit then applies.
    this.api.logout().subscribe({ error: () => this.ended(), complete: () => this.ended() });
  }

  ended(): void {
    this.auth.clear();
    this.toasts.clear();
    void this.router.navigateByUrl('/login');
  }
}
