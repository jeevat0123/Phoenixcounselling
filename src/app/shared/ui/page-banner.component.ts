import { ChangeDetectionStrategy, Component, input } from '@angular/core';

@Component({
  selector: 'app-page-banner',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="card mb-3 header banner-card">
      <div class="container banner-container">
        <div class="banner banner-text">
          <h1>{{ heading() }} <strong>at Chennai</strong></h1>
          <p class="para-text">{{ text() }}</p>
        </div>
      </div>
    </div>
  `,
  styles: `
    :host {
      display: block;
    }

    .banner-card {
      padding-top: 2%;
      border: none;
      background-color: var(--color-page);
    }

    .banner-container {
      max-width: 100%;
      padding: clamp(1rem, 5vw, 6%);
    }

    .banner-text {
      text-align: center;
    }
  `,
})
export class PageBannerComponent {
  readonly heading = input.required<string>();
  readonly text = input.required<string>();
}
