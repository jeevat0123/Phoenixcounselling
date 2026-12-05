import { ChangeDetectionStrategy, Component } from '@angular/core';
import { SITE } from '../config/site.config';

@Component({
  selector: 'app-whatsapp-button',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <a [href]="url" target="_blank" rel="noopener" aria-label="Chat on WhatsApp">
      <i class="bi bi-whatsapp" aria-hidden="true"></i>
    </a>
  `,
  styles: `
    a {
      position: fixed;
      right: 16px;
      bottom: 16px;
      z-index: 100;
      display: flex;
      align-items: center;
      justify-content: center;
      width: 52px;
      height: 52px;
      border-radius: 50%;
      background-color: var(--color-whatsapp);
      box-shadow: 2px 2px 3px var(--color-shadow);
      color: var(--color-text-inverse);
      font-size: 28px;
    }

    @media (min-width: 992px) {
      a {
        right: 40px;
        bottom: 40px;
        width: 60px;
        height: 60px;
        font-size: 30px;
      }
    }
  `,
})
export class WhatsappButtonComponent {
  protected readonly url = SITE.whatsappUrl;
}
