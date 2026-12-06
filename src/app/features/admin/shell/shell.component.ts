import {
  ChangeDetectionStrategy,
  Component,
  OnDestroy,
  OnInit,
  inject,
  signal,
} from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { IdleService } from '../core/idle.service';
import { IdleWarningComponent } from '../shared/idle-warning.component';
import { AddMenuComponent } from './add-menu.component';

/** The frame around every signed-in screen: a bottom bar on phones, a sidebar on laptops. */
@Component({
  selector: 'app-shell',
  imports: [AddMenuComponent, RouterOutlet, RouterLink, RouterLinkActive, IdleWarningComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './shell.component.html',
  styleUrl: './shell.component.css',
})
export class ShellComponent implements OnInit, OnDestroy {
  private readonly idle = inject(IdleService);

  protected readonly adding = signal(false);

  openAdd(open: boolean): void {
    this.adding.set(open);
  }

  ngOnInit(): void {
    this.idle.start();
  }

  ngOnDestroy(): void {
    this.idle.stop();
  }
}
