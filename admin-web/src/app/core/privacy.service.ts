import { DOCUMENT } from '@angular/common';
import { Injectable, inject, signal } from '@angular/core';

/** The only thing this app saves in the browser: an on/off preference, no client data. */
export const PRIVACY_KEY = 'phoenix.privacy-mode';

@Injectable({ providedIn: 'root' })
export class PrivacyService {
  private readonly document = inject(DOCUMENT);
  readonly enabled = signal(localStorage.getItem(PRIVACY_KEY) === 'on');

  constructor() {
    this.apply();
    this.document.addEventListener('visibilitychange', () => this.hideWhenAway());
  }

  set(enabled: boolean): void {
    this.enabled.set(enabled);
    localStorage.setItem(PRIVACY_KEY, enabled ? 'on' : 'off');
    this.apply();
  }

  hideWhenAway(): void {
    const away = this.document.visibilityState === 'hidden';
    this.document.documentElement.classList.toggle('page-hidden', away);
  }

  private apply(): void {
    this.document.documentElement.classList.toggle('privacy-mode', this.enabled());
  }
}
