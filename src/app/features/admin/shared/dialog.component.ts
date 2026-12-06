import { A11yModule } from '@angular/cdk/a11y';
import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';

/** A box over the screen that keeps the keyboard inside it. Escape or a tap outside closes it. */
@Component({
  selector: 'app-dialog',
  imports: [A11yModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '(keydown.escape)': 'dismissed.emit()' },
  template: `
    <button
      type="button"
      class="shade"
      tabindex="-1"
      aria-label="Close"
      (click)="dismissed.emit()"
    ></button>
    <div
      class="card customCard"
      role="dialog"
      aria-modal="true"
      [attr.aria-label]="heading()"
      cdkTrapFocus
      cdkTrapFocusAutoCapture
    >
      <h2>{{ heading() }}</h2>
      <ng-content />
    </div>
  `,
  styles: `
    :host {
      position: fixed;
      inset: 0;
      display: grid;
      place-items: end center;
      padding: 1rem;
      z-index: 25;
    }
    .shade {
      position: absolute;
      inset: 0;
      border: 0;
      background: rgb(0 0 0 / 50%);
    }
    .card {
      position: relative;
      width: min(26rem, 100%);
      max-height: 100%;
      overflow: auto;
    }
    @media (min-width: 992px) {
      :host {
        place-items: center;
      }
    }
  `,
})
export class DialogComponent {
  readonly heading = input.required<string>();
  readonly dismissed = output<void>();
}
