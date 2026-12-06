import { ChangeDetectionStrategy, Component } from '@angular/core';

@Component({
  selector: 'app-clients-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Clients</h1>
    <p class="card">The client list will appear here. This screen is built in the next step.</p>
  `,
})
export class ClientsPageComponent {}
