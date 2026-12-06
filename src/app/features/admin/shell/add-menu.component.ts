import { ChangeDetectionStrategy, Component, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { DialogComponent } from '../shared/dialog.component';

/** What the ＋ button offers. */
@Component({
  selector: 'app-add-menu',
  imports: [DialogComponent, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <app-dialog heading="Add" (dismissed)="done.emit()">
      <div class="d-grid gap-2">
        <a class="btn btn-phoenix" routerLink="/admin/add/note" (click)="done.emit()">Quick note</a>
        <a class="btn btn-phoenix-outline" routerLink="/admin/add/session" (click)="done.emit()">
          New session
        </a>
        <a class="btn btn-phoenix-outline" routerLink="/admin/clients/new" (click)="done.emit()">
          New client
        </a>
      </div>
    </app-dialog>
  `,
})
export class AddMenuComponent {
  readonly done = output<void>();
}
