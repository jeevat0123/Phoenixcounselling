import { ChangeDetectionStrategy, Component, inject, input } from '@angular/core';
import { SITE } from '../../core/config/site.config';
import { CalendlyService } from '../../core/services/calendly.service';

@Component({
  selector: 'app-booking-button',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<button type="button" (click)="book()">Book Appointment</button>`,
  styles: `
    button {
      min-height: 44px;
      padding: 6px clamp(8px, 3vw, 18px);
      border: none;
      border-radius: 5px;
      background-color: var(--color-primary);
      color: var(--color-text-inverse);
      font-family: 'Source Sans Pro', sans-serif;
      font-size: clamp(13px, 3.8vw, 17px);
      white-space: nowrap;
    }
  `,
})
export class BookingButtonComponent {
  readonly url = input<string>(SITE.calendly.default);
  private readonly calendly = inject(CalendlyService);

  book(): void {
    void this.calendly.openPopup(this.url());
  }
}
