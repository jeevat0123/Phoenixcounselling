import { Injectable } from '@angular/core';
import { Subject } from 'rxjs';

/** Tells open lists that a client file changed. Holds no client data. */
@Injectable({ providedIn: 'root' })
export class ClientChanges {
  private readonly subject = new Subject<void>();
  readonly changes = this.subject.asObservable();

  announce(): void {
    this.subject.next();
  }
}
