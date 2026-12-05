import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-not-found-page',
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="container text-center py-5">
      <h1>Page not found</h1>
      <p>The page you are looking for does not exist.</p>
      <a routerLink="/" class="btn customButton">Back to home</a>
    </div>
  `,
})
export class NotFoundPageComponent {}
