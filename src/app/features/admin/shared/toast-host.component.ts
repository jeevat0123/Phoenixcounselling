import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { ToastService } from '../core/toast.service';

@Component({
  selector: 'app-toast-host',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="host" aria-live="polite">
      @for (toast of toasts.toasts(); track toast.id) {
        <div class="note-toast">
          <span>{{ toast.message }}</span>
          @if (toast.undo) {
            <button type="button" (click)="toasts.undo(toast)">Undo</button>
          }
          <button type="button" aria-label="Dismiss" (click)="toasts.dismiss(toast.id)">✕</button>
        </div>
      }
    </div>
  `,
  styles: `
    .host {
      position: fixed;
      inset: auto 1rem calc(5rem + env(safe-area-inset-bottom)) 1rem;
      display: grid;
      justify-items: center;
      gap: 0.5rem;
      z-index: 20;
      pointer-events: none;
    }
    .note-toast {
      display: flex;
      align-items: center;
      gap: 0.75rem;
      max-width: 30rem;
      padding: 0.25rem 0.25rem 0.25rem 1rem;
      border-radius: 24px;
      background: var(--color-green-dark);
      color: var(--color-text-inverse);
      pointer-events: auto;
    }
    button {
      min-width: 44px;
      min-height: 44px;
      border: 0;
      background: transparent;
      color: inherit;
      font: inherit;
      font-weight: 700;
      cursor: pointer;
    }
  `,
})
export class ToastHostComponent {
  protected readonly toasts = inject(ToastService);
}
