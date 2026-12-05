import { DOCUMENT, Injectable, inject } from '@angular/core';
import { SITE } from '../config/site.config';
import { ScriptLoaderService } from './script-loader.service';

interface Calendly {
  initPopupWidget(options: { url: string }): void;
}

const WIDGET_SCRIPT = 'https://assets.calendly.com/assets/external/widget.js';
const WIDGET_STYLE = 'https://assets.calendly.com/assets/external/widget.css';

@Injectable({ providedIn: 'root' })
export class CalendlyService {
  private readonly loader = inject(ScriptLoaderService);
  private readonly document = inject(DOCUMENT);

  async openPopup(url: string = SITE.calendly.default): Promise<void> {
    const window = this.document.defaultView as (Window & { Calendly?: Calendly }) | null;
    if (!window) {
      return;
    }
    try {
      this.loader.loadStyle(WIDGET_STYLE);
      await this.loader.loadScript(WIDGET_SCRIPT);
      window.Calendly?.initPopupWidget({ url });
    } catch {
      // The popup is blocked or offline: send the visitor to the booking page instead.
      window.location.assign(url);
    }
  }
}
