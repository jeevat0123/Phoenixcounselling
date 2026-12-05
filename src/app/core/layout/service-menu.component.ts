import { ChangeDetectionStrategy, Component, booleanAttribute, input } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { ServiceContent } from '../../features/services/service.model';

/** The "Our services" dropdown, shared by the desktop bar and the side menu. */
@Component({
  selector: 'app-service-menu',
  imports: [RouterLink, RouterLinkActive],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="dropdown">
      <button
        type="button"
        class="nav-link dropdown-toggle toggle"
        data-bs-toggle="dropdown"
        aria-expanded="false"
      >
        <b>Our services</b>
      </button>
      <ul class="dropdown-menu menu" [class.in-sidebar]="inSidebar()">
        @for (service of services(); track service.slug) {
          <li>
            <a
              class="dropdown-item"
              routerLinkActive="active"
              [routerLink]="['/services', service.slug]"
              [attr.data-bs-dismiss]="inSidebar() ? 'offcanvas' : null"
              ><b>{{ $index + 1 }}. </b>{{ service.menuLabel }}</a
            >
          </li>
        }
      </ul>
    </div>
  `,
  styles: `
    :host {
      display: block;
    }

    .toggle {
      min-height: 44px;
      padding-inline: 0;
      border: none;
      background: none;
      color: var(--color-text);
    }

    .menu {
      width: max-content;
      max-width: min(20rem, 80vw);
      max-height: 70vh;
      overflow-y: auto;
      background-color: var(--color-sage);
    }

    /* Inside the side menu the list fills the panel and long names wrap. */
    .menu.in-sidebar {
      width: 100%;
      max-width: 100%;
    }

    .dropdown-item {
      padding-block: 0.5rem;
      white-space: normal;
    }
  `,
})
export class ServiceMenuComponent {
  readonly services = input.required<readonly ServiceContent[]>();
  readonly inSidebar = input(false, { transform: booleanAttribute });
}
