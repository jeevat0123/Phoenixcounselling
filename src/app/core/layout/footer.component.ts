import { ChangeDetectionStrategy, Component } from '@angular/core';
import { SITE } from '../config/site.config';

@Component({
  selector: 'app-footer',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './footer.component.html',
  styleUrl: './footer.component.css',
})
export class FooterComponent {
  protected readonly site = SITE;
}
