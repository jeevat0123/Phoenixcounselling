import { Injectable, signal } from '@angular/core';

/** When the server last heard from this tab. Its idle timeout counts from there. */
@Injectable({ providedIn: 'root' })
export class ServerContact {
  readonly last = signal(Date.now());

  touch(): void {
    this.last.set(Date.now());
  }
}
