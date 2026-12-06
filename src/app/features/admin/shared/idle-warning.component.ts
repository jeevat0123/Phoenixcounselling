import { A11yModule } from '@angular/cdk/a11y';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { IdleService } from '../core/idle.service';

@Component({
  selector: 'app-idle-warning',
  imports: [A11yModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (idle.secondsLeft(); as seconds) {
      <div class="backdrop">
        <div
          class="card customCard"
          role="alertdialog"
          aria-modal="true"
          aria-labelledby="idle-title"
          cdkTrapFocus
          cdkTrapFocusAutoCapture
        >
          <h2 id="idle-title">Are you still there?</h2>
          <p>You will be signed out in {{ seconds }} seconds.</p>
          <button type="button" class="btn btn-phoenix w-100" (click)="idle.active()">
            Stay signed in
          </button>
        </div>
      </div>
    }
  `,
  styles: `
    .backdrop {
      position: fixed;
      inset: 0;
      display: grid;
      place-items: center;
      padding: 1rem;
      background: rgb(0 0 0 / 50%);
      z-index: 30;
    }
    .card {
      width: min(24rem, 100%);
      margin: 0;
    }
  `,
})
export class IdleWarningComponent {
  protected readonly idle = inject(IdleService);
}
