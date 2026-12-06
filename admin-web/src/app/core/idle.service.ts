import { DOCUMENT } from '@angular/common';
import { Injectable, inject, signal } from '@angular/core';
import { ServerContact } from './activity';
import { ApiService } from './api.service';
import { SessionService } from './session.service';

export const WARN_AFTER_MS = 13 * 60_000;
export const SIGN_OUT_AFTER_MS = 15 * 60_000;
/** While someone is busy without saving anything, the server is told this often. */
export const KEEP_ALIVE_MS = 60_000;
const CHECK_EVERY_MS = 1000;
const SHARE_EVERY_MS = 5000;
const ACTIVITY_EVENTS = ['pointerdown', 'keydown', 'wheel', 'touchstart', 'input'];
export const CHANNEL = 'phoenix-activity';

/** Signs out after 15 idle minutes, with a warning at 13. All open tabs count together. */
@Injectable({ providedIn: 'root' })
export class IdleService {
  private readonly document = inject(DOCUMENT);
  private readonly api = inject(ApiService);
  private readonly session = inject(SessionService);
  private readonly contact = inject(ServerContact);

  /** Seconds until sign-out while the warning shows, otherwise null. */
  readonly secondsLeft = signal<number | null>(null);

  private lastActivity = 0;
  private lastShared = 0;
  private lastPing = 0;
  private timer: ReturnType<typeof setInterval> | null = null;
  private channel: BroadcastChannel | null = null;

  private readonly onActivity = () => this.active();
  private readonly onVisible = () => this.check();

  start(): void {
    this.stop();
    this.lastActivity = Date.now();
    this.lastShared = 0;
    this.lastPing = 0;
    this.contact.touch();
    this.channel = new BroadcastChannel(CHANNEL);
    this.channel.onmessage = () => {
      this.lastActivity = Date.now();
      this.secondsLeft.set(null);
    };
    for (const name of ACTIVITY_EVENTS) {
      this.document.addEventListener(name, this.onActivity, { capture: true, passive: true });
    }
    this.document.addEventListener('visibilitychange', this.onVisible);
    this.timer = setInterval(() => this.check(), CHECK_EVERY_MS);
  }

  stop(): void {
    if (this.timer !== null) {
      clearInterval(this.timer);
      this.timer = null;
    }
    this.channel?.close();
    this.channel = null;
    for (const name of ACTIVITY_EVENTS) {
      this.document.removeEventListener(name, this.onActivity, { capture: true });
    }
    this.document.removeEventListener('visibilitychange', this.onVisible);
    this.secondsLeft.set(null);
  }

  active(): void {
    const now = Date.now();
    // Timers sleep with the laptop: activity after the limit must not revive the session.
    if (now - this.lastActivity >= SIGN_OUT_AFTER_MS) {
      this.check();
      return;
    }
    this.lastActivity = now;
    this.secondsLeft.set(null);
    if (now - this.lastShared >= SHARE_EVERY_MS) {
      this.lastShared = now;
      this.channel?.postMessage('active');
    }
    if (now - Math.max(this.contact.last(), this.lastPing) >= KEEP_ALIVE_MS) {
      this.lastPing = now;
      this.api.me().subscribe({ error: () => undefined });
    }
  }

  check(): void {
    if (this.timer === null) {
      return;
    }
    const idle = Date.now() - this.lastActivity;
    if (idle >= SIGN_OUT_AFTER_MS) {
      this.stop();
      this.session.signOut();
    } else if (idle >= WARN_AFTER_MS) {
      this.secondsLeft.set(Math.ceil((SIGN_OUT_AFTER_MS - idle) / 1000));
    }
  }
}
